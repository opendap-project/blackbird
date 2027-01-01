"""The model's commands: the models this checkout defines, a model's description, its frame and its
QEMU arguments. None of them needs a running device."""
import json
import sys
import tomllib

from .. import compose
from .common import Out, result


def _model(args):
    return compose.load(compose.model_path(args.model))


def models(args, _):
    rows = compose.models()
    doc = [{"id": i, "name": n, "model": s} for i, n, s in rows]
    return Out("\n".join(f"{s}\t{n}\t{i}" for i, n, s in rows), doc)


def describe(args, _):
    text = compose.description(_model(args))
    if not args.json:
        sys.stdout.write(text)
        return Out()
    return Out(doc=result("describe", description=tomllib.loads(text)))


def frame(args, _):
    f = compose.frame(_model(args))
    if f is None:
        raise ValueError(f"{args.model} describes no frame")
    return Out(json.dumps(f), f)


def qemu_args(args, _):
    values = dict(v.split("=", 1) for v in args.values)
    argv = compose.qemu_args(_model(args), values)
    return Out("\n".join(argv), result("qemu-args", args=argv))


def add(sub, common):
    sub.add_parser("models", parents=[common], help="the models this checkout defines").set_defaults(handler=models)
    sub.add_parser("describe", parents=[common], help="the model's device description (TOML)").set_defaults(handler=describe)
    sub.add_parser("frame", parents=[common],
                   help="how a window draws the device around its screen (JSON)").set_defaults(handler=frame)
    s = sub.add_parser("qemu-args", parents=[common], help="the model's QEMU arguments, one per line (for inspection)")
    s.add_argument("values", nargs="*", metavar="KEY=VALUE")
    s.set_defaults(handler=qemu_args)
