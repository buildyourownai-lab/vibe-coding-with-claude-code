#!/usr/bin/env python3
"""Offline support CLI. JSON stdout; safe value-free errors; no project execution."""
import argparse
import subprocess
import sys
from pathlib import Path

sys.dont_write_bytecode = True

from studyailab_core import VERSION
from studyailab_core.core import Bundle, Invalid, Project, assemble_chunks, canonical, parse_json, read_file, read_json, require


def read_receipt(root, name):
    """Accept Windows line endings only for a locally supplied receipt."""
    data = read_file(root, name, allow_state=True)
    return parse_json(data.removeprefix(b"\xef\xbb\xbf").replace(b"\r\n", b"\n"))


def verify_chunks(metadata_path, chunk_paths):
    """Per-chunk and combined UTF-8 byte length/SHA check of saved MCP contract responses."""
    require(metadata_path and chunk_paths, "Metadata and chunk files are required")
    meta = parse_json(Path(metadata_path).read_bytes())
    data = meta.get("data") if isinstance(meta, dict) else None
    require(isinstance(data, dict) and data.get("status") == "chunked"
            and data.get("chunk_count") == len(chunk_paths), "Chunk metadata mismatch")
    chunks = [parse_json(Path(p).read_bytes()) for p in chunk_paths]
    contract = assemble_chunks(chunks, meta.get("content_revision"), data.get("byte_sha256"), data.get("byte_length"))
    for c in chunks:
        require(all(c.get(k) == meta.get(k) for k in ("book_id", "edition_id", "bundle_sha256")), "Chunk identity mismatch")
    return {"status": "verified_chunks", "chunk_count": len(chunks), "byte_length": data["byte_length"],
            "byte_sha256": data["byte_sha256"],
            "contract_text": contract}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["doctor", "inspect", "prompt", "hint", "progress", "record",
                                           "verify-bundle", "verify-chunks", "auto-start", "auto-status", "auto-record",
                                           "auto-environment"])
    parser.add_argument("--bundle", help="Pinned manifest.json path (required except verify-chunks)")
    parser.add_argument("--book")
    parser.add_argument("--edition", help=argparse.SUPPRESS)
    parser.add_argument("--metadata", help="verify-chunks: saved raw 'chunked' MCP response file")
    parser.add_argument("--chunks", nargs="+", help="verify-chunks: saved raw chunk response files, in index order")
    parser.add_argument("--chapter")
    parser.add_argument("--project")
    parser.add_argument("--workspace", help="auto-record: current Code workspace")
    parser.add_argument("--mode", choices=["chapter", "part", "book"], help="auto-start: where to stop")
    destination = parser.add_mutually_exclusive_group()
    destination.add_argument("--end-chapter", help="auto-start chapter mode: ending chapter number")
    destination.add_argument("--end-part", type=int, help="auto-start PART mode: ending PART number")
    parser.add_argument("--step", help="auto-start: pending step, auto-record: step just checked")
    parser.add_argument("--prompt-id")
    parser.add_argument("--topic")
    parser.add_argument("--level", type=int, default=1)
    parser.add_argument("--explicit-solution", action="store_true")
    parser.add_argument("--evidence", help="Redacted JSON path relative to project")
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--rebind", action="store_true", help="Explicit record request after project move; preserves history")
    args = parser.parse_args(argv)
    try:
        if sys.version_info < (3, 10):
            raise Invalid("Python 3.10 or newer required")
        if (args.apply and args.command not in {"record", "auto-environment"}) or (args.rebind and args.command != "record"):
            raise Invalid("Apply or rebind is unavailable for this command")
        if args.command != "auto-start" and (args.end_chapter is not None or args.end_part is not None):
            raise Invalid("An ending position requires auto-start")
        if args.command == "verify-chunks":
            result = verify_chunks(args.metadata, args.chunks)
            sys.stdout.buffer.write(canonical(result) + b"\n")
            return 0
        require(args.bundle, "Bundle manifest is required")
        bundle = Bundle(args.bundle, args.book, args.edition)
        result = {"support_version": VERSION, "book_id": bundle.manifest["book_id"],
                  "bundle_sha256": bundle.manifest["bundle_sha256"]}
        if args.command.startswith("auto-"):
            from studyailab_core.automatic import Automatic, inspect_environment, safe_path
            require(args.project, "Automatic mode needs the practice root")
            automatic = Automatic(bundle, args.project)
            if args.command == "auto-environment":
                result["data"] = inspect_environment(automatic.root, args.apply)
            elif args.command == "auto-start":
                end_chapter = args.end_chapter
                if end_chapter is not None:
                    require(len(end_chapter) in (1, 2) and end_chapter.isascii() and end_chapter.isdecimal(),
                            "Use an ending chapter number")
                    end_chapter = end_chapter.zfill(2)
                result["data"] = automatic.start(args.chapter, args.mode, args.step,
                                                 end_chapter=end_chapter, end_part=args.end_part)
            elif args.command == "auto-status":
                result["data"] = automatic.status()
            else:
                require(args.workspace and args.chapter and args.step and args.evidence,
                        "Record needs a workspace, chapter, step and receipt")
                safe_path(automatic.root, args.evidence, allow_state=True)
                receipt = read_receipt(automatic.root, args.evidence)
                result["data"] = automatic.record(args.chapter, args.step, args.workspace, receipt)
        elif args.command in {"verify-bundle", "doctor"}:
            if args.command == "doctor" and args.project:
                Project(args.project).state()
            result.update({"status": "verified_bundle", "chapter_count": len(bundle.contracts),
                           "project_executed": False, "actual_host_verified": False})
        else:
            bundle.chapter(args.chapter)
            if args.command == "inspect":
                result["data"] = bundle.chapter(args.chapter)
            elif args.command == "prompt":
                result["data"] = bundle.prompt(args.chapter, args.prompt_id)
            elif args.command == "hint":
                result["data"] = bundle.hint(args.chapter, args.topic, args.level, args.explicit_solution)
            else:
                if not args.project:
                    raise Invalid("Project is required")
                project = Project(args.project)
                if args.command == "progress":
                    result["data"] = project.progress(bundle, args.chapter)
                else:
                    evidence = read_json(project.root, args.evidence)
                    result["data"] = project.record(bundle, args.chapter, evidence, args.apply, args.rebind)
        sys.stdout.buffer.write(canonical(result) + b"\n")
        return 0
    except (Invalid, OSError, ValueError, TypeError, KeyError, RecursionError, subprocess.TimeoutExpired):
        # Do not echo supplied values, paths, file content or provider errors.
        sys.stderr.write("Study AI Lab: validation failed; check pinned files, required arguments and redacted evidence.\n")
        return 2


if __name__ == "__main__":
    sys.exit(main())
