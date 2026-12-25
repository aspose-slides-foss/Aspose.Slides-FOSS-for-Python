from __future__ import annotations
from typing import TYPE_CHECKING
from .IBaseChartValue import IBaseChartValue

if TYPE_CHECKING:
    from .DataSourceType import DataSourceType


class BaseChartValue(IBaseChartValue):
    """Base class for chart value types."""

    @property
    def data_source_type(self) -> DataSourceType:
        return self._data_source_type

    @data_source_type.setter
    def data_source_type(self, value: DataSourceType):
        self._data_source_type = value

    @property
    def data(self) -> object:
        # A value read from a workbook cell is that cell's value.
        cell = self._worksheet_cell()
        return cell.value if cell is not None else self._data

    @data.setter
    def data(self, value: object):
        cell = self._worksheet_cell()
        if cell is not None:
            cell.value = value
        else:
            self._data = value

    def _worksheet_cell(self):
        from .ChartDataCell import ChartDataCell
        from .DataSourceType import DataSourceType
        if self._data_source_type == DataSourceType.WORKSHEET and isinstance(self._data, ChartDataCell):
            return self._data
        return None

    def _init_internal(self, data_source_type: 'DataSourceType', data: object = None):
        self._data_source_type = data_source_type
        self._data = data
