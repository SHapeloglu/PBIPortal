"""pbikit: Power BI .pbix modellerini incelemek, belgelemek, denetlemek ve karşılaştırmak için araçlar.

Paket içe aktarıldığında pbixray yüklenmez; .pbix okuma yalnızca gerektiğinde yapılır.
"""

from .model import Column, ModelSnapshot, Measure, Query, Relationship, is_auto_table

__version__ = "0.1.0"

__all__ = [
    "Column",
    "Measure",
    "ModelSnapshot",
    "Query",
    "Relationship",
    "is_auto_table",
    "__version__",
]
