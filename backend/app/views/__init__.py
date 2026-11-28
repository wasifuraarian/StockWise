"""View layer (MVC: View).

The React application in `frontend/src/features` is the user facing view: the
pages the browser renders. These modules are the API side of that view.

A controller hands a model object to the matching view function, and the view
binds it to the response contract and renders the JSON the page receives -
exactly the "controller passes data to the view, view renders" step of MVC.
"""

from typing import Any


def bind(schema: type, record: Any) -> dict:
    """Render one model instance through a response schema."""
    return schema.model_validate(record).model_dump(mode="json")
