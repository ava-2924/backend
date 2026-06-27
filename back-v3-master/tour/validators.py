from django.core.exceptions import ValidationError
import re


def validate_jalali_date(value):
    """
    Validate Jalali date format (YYYY-MM-DD).
    
    Validates:
    - Format is YYYY-MM-DD
    - Year is a positive integer
    - Month is between 1-12
    - Day is valid for the given month (basic validation)
    """
    if not value or value.strip() == '':
        return
    
    # Check format matches YYYY-MM-DD
    pattern = r'^\d{4}-\d{2}-\d{2}$'
    if not re.match(pattern, value):
        raise ValidationError(
            'Jalali date must be in YYYY-MM-DD format (e.g., 1404-09-10).'
        )
    
    try:
        parts = value.split('-')
        year = int(parts[0])
        month = int(parts[1])
        day = int(parts[2])
        
        # Validate year (Jalali calendar starts around 622 CE, reasonable range: 1300-1500)
        if year < 1300 or year > 1500:
            raise ValidationError(
                f'Jalali year must be between 1300 and 1500. Got {year}.'
            )
        
        # Validate month
        if month < 1 or month > 12:
            raise ValidationError(
                f'Jalali month must be between 1 and 12. Got {month}.'
            )
        
        # Validate day (basic check - days in Jalali months: 1-31)
        if day < 1 or day > 31:
            raise ValidationError(
                f'Jalali day must be between 1 and 31. Got {day}.'
            )
        
        # Basic validation for month-specific day limits
        # First 6 months have 31 days, next 5 have 30, last month varies (29/30)
        if month <= 6:
            max_day = 31
        elif month <= 11:
            max_day = 30
        else:  # Month 12 (Esfand)
            # Esfand has 29 days in common years, 30 in leap years
            # For simplicity, allow both 29 and 30
            max_day = 30
        
        if day > max_day:
            raise ValidationError(
                f'Day {day} is not valid for Jalali month {month}. Maximum is {max_day}.'
            )
            
    except ValueError as e:
        raise ValidationError(
            f'Invalid Jalali date format. All parts must be numbers. Error: {str(e)}'
        )

