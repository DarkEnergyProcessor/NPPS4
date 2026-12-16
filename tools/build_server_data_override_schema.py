import json
import pathlib

import npps4.script_dummy  # isort:skip
from npps4.data import merger


def main() -> None:
    output = pathlib.Path(__file__).resolve().parents[1] / "npps4" / "server_data_override_schema.json"
    schema = merger.SerializedServerDataDiff.model_json_schema(mode="validation")
    output.write_text(json.dumps(schema, indent="\t", ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
