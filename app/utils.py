# Built-in
import math

# External
import pandas as pd


def convert_to_milliseconds(time_str):
    """
    Converts a time string to milliseconds.

    Args:
    - time_str (str): The time string to be converted.

    Returns:
    - int: The time in milliseconds.
    """

    if pd.isnull(time_str):
        return None
    time_obj = pd.to_timedelta(time_str)
    return int(time_obj.total_seconds() * 1000)


def validate_float(text, key):
    """
    Validates a float value in a dictionary.

    Args:
    - text (dict): The dictionary containing the value to be validated.
    - key (str): The key of the value to be validated.

    Returns:
    - float or None: The validated float value, or None if the value is None or NaN.
    """

    value = text.get(key, None)
    if value is None or (isinstance(value, float) and math.isnan(value)):
        value = None
    return value
