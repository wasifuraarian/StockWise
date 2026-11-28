"""Controller layer (MVC: Controller).

One controller per resource. A controller handles the request, applies every
business rule, asks its model for data and passes the result to the view.
Routes call controllers; controllers never contain SQL.
"""
