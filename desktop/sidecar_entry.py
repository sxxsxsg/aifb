import runpy
import sys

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
