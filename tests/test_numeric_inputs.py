import pytest

from patient_risk.serving.predict import validate_input
from test_methodology import synthetic_frame


@pytest.mark.parametrize('column', ['number_inpatient', 'admission_type_id'])
@pytest.mark.parametrize('value', [True, ' ', '0x10', 2**53, [], {'bad': 1}])
def test_integer_fields_reject_boolean_objects_and_precision_loss(column, value):
    frame = synthetic_frame(3)
    frame[column] = frame[column].astype(object)
    frame.at[0, column] = value
    with pytest.raises((ValueError, TypeError)):
        validate_input(frame, 'los')


@pytest.mark.parametrize('value', [' 2 ', '2.0', '2e0'])
def test_regular_decimal_formats_remain_valid(value):
    frame = synthetic_frame(3)
    frame['number_inpatient'] = frame.number_inpatient.astype(object)
    frame.at[0, 'number_inpatient'] = value
    assert validate_input(frame, 'los').number_inpatient.iloc[0] == 2
