from typing import Any

from .base import Faker


class Table(Faker):
    """A filled table with the initial size of the block."""

    def __call__(self, block: Any = None) -> dict:
        rows = block.table_options.get("startRows", 3)
        columns = block.table_options.get("startCols", 3)
        return {
            "data": [
                [f"{row + 1}.{column + 1}" for column in range(columns)] for row in range(rows)
            ],
            "first_row_is_table_header": False,
            "first_col_is_header": False,
            "table_header_choice": "neither",
        }
