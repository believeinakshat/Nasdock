"""Work out which days the US stock market will be open."""
import pandas as pd
from pandas.tseries.holiday import AbstractHolidayCalendar, GoodFriday, Holiday, USLaborDay, USMartinLutherKingJr, \
    USMemorialDay, USPresidentsDay, USThanksgivingDay, nearest_workday, sunday_to_monday
from pandas.tseries.offsets import CustomBusinessDay


class MarketHolidays(AbstractHolidayCalendar):
    rules = [
        Holiday("New Year's Day", month=1, day=1, observance=sunday_to_monday),
        USMartinLutherKingJr, USPresidentsDay, GoodFriday, USMemorialDay,
        Holiday("Juneteenth", month=6, day=19, start_date="2022-01-01", observance=nearest_workday),
        Holiday("Independence Day", month=7, day=4, observance=nearest_workday),
        USLaborDay, USThanksgivingDay,
        Holiday("Christmas Day", month=12, day=25, observance=nearest_workday),
    ]


OPEN_DAYS = CustomBusinessDay(calendar=MarketHolidays())


def next_days(last: pd.Timestamp, count: int) -> list[pd.Timestamp]:
    """The next days the market should be open. One-off closures can't be known in advance."""
    return list(pd.date_range(last + OPEN_DAYS, periods=count, freq=OPEN_DAYS))
