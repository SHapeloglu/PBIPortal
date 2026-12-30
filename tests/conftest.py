import pytest

from pbikit.model import Column, Measure, ModelSnapshot, Query, Relationship

AUTO = "LocalDateTable_0f8fad5b-d9cb-469f-a165-70867728950e"
SECRET_VALUE = "gizli123"


@pytest.fixture
def sample_model() -> ModelSnapshot:
    """Bilerek sorunlu bir model: her kural için en az bir örnek içerir."""
    return ModelSnapshot(
        source="satis.pbix",
        model_size_bytes=12345,
        tables=["Sales", "Customers", "Sheet1", AUTO, "Orphan"],
        columns=[
            Column("Sales", "Amount", "decimal"),
            Column("Customers", "CustomerID", "Int64"),
            Column("Sheet1", "GDP", "double"),
            Column(AUTO, "Date", "datetime64[ns]"),
        ],
        measures=[
            Measure("Sales", "Total Sales", "SUM(Sales[Amount])", "Temel", "Toplam satış"),
            Measure("Sales", "Empty", "   ", None, None),
            Measure("Sheet1", "Average GDP", "AVERAGE(Sheet1[GDP])", None, None),
        ],
        relationships=[
            Relationship("Sales", "CustomerID", "Customers", "CustomerID", True, "M:1", "Single"),
            Relationship("Sheet1", "Kod", "Customers", "Kod", True, "M:M", "Both"),
            Relationship("Sales", "Eski", "Customers", "Yeni", False, "M:1", "Single"),
        ],
        queries=[
            Query(
                "Sales",
                f'let Kaynak = Sql.Database("localhost", "db", [Password="{SECRET_VALUE}"]) in Kaynak',
            ),
        ],
    )
