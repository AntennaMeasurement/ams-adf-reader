import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "src"))
amsadfreader = __import__("ams-adf-reader")
Measurement = amsadfreader.Measurement


def test_measurement_loads_included_adf():
  measurement_file = pathlib.Path(__file__).parent / "NFScan.adf"
  measurement = Measurement(measurement_file)

  assert measurement.start is not None
  assert measurement.finish is not None
  assert measurement.duration == 1441.0
  assert len(measurement.axes) == 4
  assert hasattr(measurement, "freqSize")


def test_measurement_export_data():
  measurement_file = pathlib.Path(__file__).parent / "NFScan.adf"
  measurement = Measurement(measurement_file)

  data = measurement.hdf['Radiation Pattern']['Radiation Pattern'][:]
  assert data is not None
  measurement.exportData()


