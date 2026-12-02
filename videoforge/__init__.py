def __getattr__(name):
    if name == "models":
        from .models import models
        return models
    raise AttributeError(name)
