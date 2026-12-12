from __future__ import annotations

import asyncio
import inspect
from typing import TYPE_CHECKING
from uuid import uuid4

import pytest
from langchain_tests.integration_tests import SandboxIntegrationTests
from microsandbox import Sandbox

from langchain_microsandbox import MicrosandboxSandbox

if TYPE_CHECKING:
    from collections.abc import Iterator

    from deepagents.backends.protocol import SandboxBackendProtocol

TIMEOUT_EXIT_CODE = 124
TIMEOUT_SECONDS = 1


async def _create_sandbox(name: str) -> Sandbox:
    return await Sandbox.create(
        name,
        image="python:3.13-slim",
        ephemeral=True,
    )


async def _stop_sandbox(sandbox: Sandbox) -> None:
    name = sandbox.name
    if inspect.isawaitable(name):
        name = await name
    await sandbox.stop()

    page = await Sandbox.list()
    if name in {item.name for item in page.sandboxes}:
        await Sandbox.remove(name)
        page = await Sandbox.list()
    assert name not in {item.name for item in page.sandboxes}


class TestMicrosandboxSandboxStandard(SandboxIntegrationTests):
    @pytest.fixture(scope="class")
    @classmethod
    def sandbox_backend(
        cls,
        sandbox: SandboxBackendProtocol,
    ) -> SandboxBackendProtocol:
        return sandbox

    @pytest.fixture(scope="class")
    @classmethod
    def sandbox(cls) -> Iterator[SandboxBackendProtocol]:
        sandbox = asyncio.run(
            _create_sandbox(f"deepagents-integration-{uuid4().hex[:8]}")
        )
        try:
            backend = asyncio.run(MicrosandboxSandbox.create(sandbox))
            yield backend
        finally:
            asyncio.run(_stop_sandbox(sandbox))

    @pytest.fixture(autouse=True)
    def _check_legacy_expectations(self, request: pytest.FixtureRequest) -> None:
        # langchain-tests 1.1.9 and 1.2.0 still assert the old file contract.
        # Keep executing those cases and surface any upstream change as XPASS.
        if request.node.name == "test_write_existing_file_fails":
            reason = "BaseSandbox.write replaces existing files"
        elif request.node.name in {
            "test_glob",
            "test_glob_basic_pattern",
            "test_glob_with_directories",
            "test_glob_hidden_files_explicitly",
            "test_glob_with_character_class",
            "test_glob_with_question_mark",
        }:
            reason = "BaseSandbox.glob returns absolute file paths"
        else:
            return
        request.node.add_marker(
            pytest.mark.xfail(strict=True, raises=AssertionError, reason=reason)
        )

    async def test_overwrite_existing_file(
        self, sandbox_backend: SandboxBackendProtocol, sandbox_test_root: str
    ) -> None:
        path = f"{sandbox_test_root}/file.txt"
        assert (await sandbox_backend.awrite(path, "initial")).error is None
        assert sandbox_backend.write(path, "second").error is None
        assert sandbox_backend.download_files([path])[0].content == b"second"
        assert (await sandbox_backend.awrite(path, "last")).error is None
        assert (await sandbox_backend.adownload_files([path]))[0].content == b"last"

    @pytest.mark.parametrize(
        ("pattern", "expected"),
        [
            ("*.py", ["sub/x.py"]),
            ("*", ["file1.txt", "file2.txt", "file10.txt", "sub/x.py"]),
            (".*", [".hidden"]),
            ("file[1-2].txt", ["file1.txt", "file2.txt"]),
            ("file?.txt", ["file1.txt", "file2.txt"]),
        ],
    )
    async def test_glob_paths_round_trip(
        self,
        sandbox_backend: SandboxBackendProtocol,
        sandbox_test_root: str,
        pattern: str,
        expected: list[str],
    ) -> None:
        root = sandbox_test_root
        names = ["file1.txt", "file2.txt", "file10.txt", "sub/x.py", ".hidden"]
        uploads = await sandbox_backend.aupload_files(
            [(f"{root}/{name}", name.encode()) for name in names]
        )
        assert all(item.error is None for item in uploads)
        for result in (
            sandbox_backend.glob(pattern, path=root),
            await sandbox_backend.aglob(pattern, path=root),
        ):
            assert result.error is None
            assert result.matches
            paths = sorted(item["path"] for item in result.matches)
            assert paths == sorted(f"{root}/{name}" for name in expected)
            downloads = await sandbox_backend.adownload_files(paths)
            assert all(
                item.content == item.path.removeprefix(f"{root}/").encode()
                for item in downloads
            )

    async def test_batch_continues_after_invalid_filename(
        self, sandbox_backend: SandboxBackendProtocol, sandbox_test_root: str
    ) -> None:
        bad = f"{sandbox_test_root}/" + "x" * 300
        good = f"{sandbox_test_root}/good"
        uploads = await sandbox_backend.aupload_files([(bad, b"bad"), (good, b"ok")])
        downloads = await sandbox_backend.adownload_files([bad, good])
        for results in (uploads, downloads):
            assert [item.path for item in results] == [bad, good]
            assert [item.error for item in results] == ["invalid_path", None]
        assert downloads[1].content == b"ok"

    async def test_zero_disables_execution_timeout(
        self, sandbox_backend: SandboxBackendProtocol
    ) -> None:
        result = await sandbox_backend.aexecute("sleep 0.1 && echo done", timeout=0)
        assert result.exit_code == 0
        assert result.output.strip() == "done"

    async def test_aexecute_timeout_maps_to_exit_124(
        self,
        sandbox_backend: SandboxBackendProtocol,
    ) -> None:
        result = await sandbox_backend.aexecute("sleep 5", timeout=TIMEOUT_SECONDS)

        assert result.exit_code == TIMEOUT_EXIT_CODE
        assert result.output == f"Command timed out after {TIMEOUT_SECONDS} seconds"
