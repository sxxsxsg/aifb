import os
import runpy
import sys

# The desktop shell spawns us without a console; rich progress bars in
# upstream downloads then crash flushing to an invalid handle
# (OSError Errno 22 on Windows). Force dumb-terminal rendering.
os.environ.setdefault("TERM", "dumb")
os.environ.setdefault("NO_COLOR", "1")
for _name in ("stdout", "stderr"):
    _stream = getattr(sys, _name, None)
    try:
        _stream.write("")
        _stream.flush()
    except Exception:
        setattr(sys, _name, open(os.devnull, "w"))

if __name__ == "__main__":
    # camoucore's GPU probe re-invokes sys.executable with `-m <module>`;
    # in the frozen sidecar sys.executable is this binary, so honour -m.
    if len(sys.argv) >= 3 and sys.argv[1] == "-m":
        module = sys.argv[2]
        sys.argv = [module, *sys.argv[3:]]
        runpy.run_module(module, run_name="__main__", alter_sys=True)
    else:
        from aifb.cli import app

        app()
