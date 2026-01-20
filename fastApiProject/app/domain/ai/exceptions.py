class ModelNotFoundError(Exception):
    """
    Exception levée lorsqu'un modèle demandé n'existe pas.
    """
    pass

class UnsupportedModelTypeError(Exception):
    """
    Exception levée lorsqu'un type de modèle n'est pas supporté par la factory.
    """
    pass
