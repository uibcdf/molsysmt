"""Read the key/value settings emitted by GROMACS for inspection."""


def read_settings(text):
    settings = {}
    for line in text.splitlines():
        name, separator, value = line.partition(";")[0].partition("=")
        if separator:
            settings[name.strip().lower().replace("_", "-")] = value.strip()
    return settings
