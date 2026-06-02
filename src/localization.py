import io

def load_locale_dict(
    localization_path: str,
    delimiter: str = ','
) -> dict[str, str]:
    localization_dict: dict[str, str] = dict()
    csvfile: io.TextIOWrapper
    with open(localization_path, "r") as csvfile:
        line: str
        for line in csvfile:
            line = line.strip()
            if not line:
                continue
            key: str
            val: str
            key, val = line.split(delimiter, 1)
            localization_dict[key] = val
    return localization_dict
