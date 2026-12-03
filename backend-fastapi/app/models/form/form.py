from typing import Any

from pydantic import BaseModel


class FormValuesPost(BaseModel):
    """The values typed into a form, keyed by flat composition key.

    The keys are the flat keys the composition is sent with
    (``prescription/medication_order:0/narrative``), so what is stored is
    what will be posted.
    """

    values: dict[str, Any]
