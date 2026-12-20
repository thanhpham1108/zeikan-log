"""Print an optional psql staging import. Never opens a connection."""

from common import *


def commands():
    mapping = {
        "bool": "boolean",
        "int64": "bigint",
        "date": "date",
        "string": "text",
        "list[string]": "jsonb",
    }
    print(r"\set ON_ERROR_STOP on")
    print("BEGIN;")
    for tab, fields in read(META / "schema.json").items():
        pk = {
            "hs_codes": "record_id",
            "sources": "source_id",
            "notes": "note_id",
            "hierarchy": "node_id",
        }[tab]
        cols = [
            f""" "{x["field"]}" {mapping[x["type"]]}"""
            + (" PRIMARY KEY" if x["field"] == pk else "" if x["nullable"] else " NOT NULL")
            for x in fields
        ]
        if tab == "hs_codes":
            cols += [
                " CHECK (hs_code ~ '^[0-9]{8}$')",
                " UNIQUE(country_code,nomenclature_version,hs_code)",
            ]
        print(f"CREATE TABLE stage_{tab} (\n" + ",\n".join(cols) + "\n);")
        print(
            rf"\copy stage_{tab} FROM 'exports/csv/{tab}.csv' WITH (FORMAT csv, HEADER true, ENCODING 'UTF8')"
        )
        print(f"SELECT count(*) AS {tab} FROM stage_{tab};")
    print(
        "SELECT hs_code, jsonb_array_length(hierarchy_node_ids) FROM stage_hs_codes WHERE hs_code='01012100';"
    )
    print("COMMIT;")


if __name__ == "__main__":
    commands()
