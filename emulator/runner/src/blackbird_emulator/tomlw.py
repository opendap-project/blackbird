"""The runner's one TOML writer: the plain values a device description holds (strings, numbers,
booleans), tables, and lists of tables, in the order given. Reading is tomllib's."""


def value(v):
    if isinstance(v, str):
        return '"' + v.replace("\\", "\\\\").replace('"', '\\"') + '"'
    if isinstance(v, bool):
        return "true" if v else "false"
    return str(v)


def keys(values, skip=()):
    """`key = value` lines of a table's plain keys, leaving out `skip` and nested lists."""
    return [f"{k} = {value(v)}" for k, v in values.items() if k not in skip and not isinstance(v, list)]


def table(name, values, skip=()):
    """A table: a blank line, its header and its plain keys, then each list of tables under it as
    [[name.key]]."""
    out = ["", f"[{name}]"] + keys(values, skip)
    for k, items in values.items():
        if isinstance(items, list) and k not in skip:
            for item in items:
                out += array_item(f"{name}.{k}", item)
    return out


def array_item(name, values, skip=()):
    """One table of a list of tables: a blank line, [[name]] and its plain keys."""
    return ["", f"[[{name}]]"] + keys(values, skip)


def document(lines):
    """The lines as a file: joined, ending in a newline."""
    return "\n".join(lines) + "\n"
