import os, pathlib, datetime, shutil
from enum import Flag, auto
import h5py
import pynsi

class MeasurementType(Flag):
  PLANAR_XSCAN             = auto()
  PLANAR_YSCAN             = auto()
  PLANAR_YSCAN_FAKESTEP    = auto()
  # NOTE: Flag members are bit masks, so a single member like PLANAR_YSCAN is not equal
  # to the combined group PLANAR. Use membership tests such as
  # `self.type in MeasurementType.PLANAR` or `bool(self.type & MeasurementType.PLANAR)`.
  PLANAR                    = PLANAR_XSCAN | PLANAR_YSCAN | PLANAR_YSCAN_FAKESTEP
  CYLINDIRICAL_YSCAN        = auto()
  CYLINDIRICAL_AZIMUTHSCAN  = auto()
  CYLINDIRICAL              = CYLINDIRICAL_YSCAN | CYLINDIRICAL_AZIMUTHSCAN
  CUT_AZIMUTHSCAN           = auto()
  CUT_AZIMUTHSCAN_SINGLEPOL = auto()
  CUT_YSCAN                 = auto()
  CUT_AZIMUTHSCAN_FAKESTEP  = auto()
  CUSTOM                    = auto()

class Measurement:

  r""" Antenna Measurement System (AMS) data file object

  Parameters
  ----------
  filename : str
             measurement file name

  """
  def __init__(self, filename: str):
    if os.path.exists(filename):
      if pathlib.Path(filename).suffix == ".adf":
        self.filename = filename
        self.folder   = pathlib.Path(filename).parent.resolve()
        self.basename = pathlib.Path(filename).stem
        self.hdf      = h5py.File(filename, 'r')

        try:
          datetimestr = self.hdf['Radiation Pattern']['ATTRIBUTES']['History'].attrs['Measurement Start'].strip()
          self.start  = datetime.datetime.strptime(datetimestr, "%a %b %d %H:%M:%S %Y").replace(tzinfo=datetime.timezone.utc)
          datetimestr = self.hdf['Radiation Pattern']['ATTRIBUTES']['History'].attrs['Measurement Finished'].strip()
          self.finish = datetime.datetime.strptime(datetimestr, "%a %b %d %H:%M:%S %Y").replace(tzinfo=datetime.timezone.utc)
          self.duration = (self.finish - self.start).total_seconds()
        except (KeyError, TypeError, ValueError):
          self.start    = None
          self.finish   = None
          self.duration = None

        self.axes = tuple(self.hdf['Radiation Pattern']['Radiation Pattern'].attrs['DIMENSION_LABELS'])
        self.axesValues = ()
        for item in self.axes:
          self.axesValues += (self.hdf['Radiation Pattern'][item][:],)
        
        if self.axes[0] == "Pol" and self.axes[1] == "x" and self.axes[2] == "y" and self.axes[3] == "Frequency":
          self.type = MeasurementType.PLANAR_YSCAN
          self.stepSize = self.hdf['Radiation Pattern']['x'].attrs["Size"]
          self.scanSize = self.hdf['Radiation Pattern']['y'].attrs["Size"]
          self.freqSize = self.hdf['Radiation Pattern']['Frequency'].attrs["Size"]
        elif self.axes[0] == "Pol" and self.axes[1] == "y" and self.axes[2] == "x" and self.axes[3] == "Frequency":
          self.type = MeasurementType.PLANAR_XSCAN
          self.stepSize = self.hdf['Radiation Pattern']['y'].attrs["Size"]
          self.scanSize = self.hdf['Radiation Pattern']['x'].attrs["Size"]
          self.freqSize = self.hdf['Radiation Pattern']['Frequency'].attrs["Size"]
        elif self.axes[0] == "Pol" and self.axes[1] == "z" and self.axes[2] == "y" and self.axes[3] == "Frequency":
          self.type = MeasurementType.PLANAR_YSCAN_FAKESTEP
          self.stepSize = self.hdf['Radiation Pattern']['z'].attrs["Size"]
          self.scanSize = self.hdf['Radiation Pattern']['y'].attrs["Size"]
          self.freqSize = self.hdf['Radiation Pattern']['Frequency'].attrs["Size"]
        elif self.axes[0] == "Pol" and self.axes[1] == "Azimuth" and self.axes[2] == "y" and self.axes[3] == "Frequency":
          self.type = MeasurementType.CYLINDIRICAL_YSCAN
          self.stepSize = self.hdf['Radiation Pattern']['Azimuth'].attrs["Size"]
          self.scanSize = self.hdf['Radiation Pattern']['y'].attrs["Size"]
          self.freqSize = self.hdf['Radiation Pattern']['Frequency'].attrs["Size"]
        elif self.axes[0] == "Pol" and self.axes[1] == "y" and self.axes[2] == "Azimuth" and self.axes[3] == "Frequency":
          self.type = MeasurementType.CYLINDIRICAL_AZIMUTHSCAN
          self.stepSize = self.hdf['Radiation Pattern']['y'].attrs["Size"]
          self.scanSize = self.hdf['Radiation Pattern']['Azimuth'].attrs["Size"]
          self.freqSize = self.hdf['Radiation Pattern']['Frequency'].attrs["Size"]
        elif self.axes[0] == "Pol" and self.axes[1] == "Azimuth" and self.axes[2] == "Frequency":
          self.type = MeasurementType.CUT_AZIMUTHSCAN
          self.scanSize = self.hdf['Radiation Pattern']['Azimuth'].attrs["Size"]
          self.freqSize = self.hdf['Radiation Pattern']['Frequency'].attrs["Size"]
        elif self.axes[0] == "Azimuth" and self.axes[1] == "Frequency":
          self.type = MeasurementType.CUT_AZIMUTHSCAN_SINGLEPOL
          self.scanSize = self.hdf['Radiation Pattern']['Azimuth'].attrs["Size"]
          self.freqSize = self.hdf['Radiation Pattern']['Frequency'].attrs["Size"]
        elif self.axes[0] == "Pol" and self.axes[1] == "y" and self.axes[2] == "Frequency":
          self.type = MeasurementType.CUT_YSCAN
          self.scanSize = self.hdf['Radiation Pattern']['y'].attrs["Size"]
          self.freqSize = self.hdf['Radiation Pattern']['Frequency'].attrs["Size"]
        elif self.axes[0] == "Pol" and self.axes[1] == "z" and self.axes[2] == "Azimuth" and self.axes[3] == "Frequency":
          self.type = MeasurementType.CUT_AZIMUTHSCAN_FAKESTEP
          self.stepSize = self.hdf['Radiation Pattern']['z'].attrs["Size"]
          self.scanSize = self.hdf['Radiation Pattern']['Azimuth'].attrs["Size"]
          self.freqSize = self.hdf['Radiation Pattern']['Frequency'].attrs["Size"]
        else:
          self.type = MeasurementType.CUSTOM
        
        self.data = self.hdf['Radiation Pattern']['Radiation Pattern'][:].tolist()

        try:
          self.axesPositionsInitial = self.hdf['Radiation Pattern']['ATTRIBUTES']['Status after Init'].attrs['Positions']
          self.axesPositionsEnd     = self.hdf['Radiation Pattern']['ATTRIBUTES']['Status after Measurement'].attrs['Positions']
        except KeyError:
          self.axesPositionsInitial = None
          self.axesPositionsEnd     = None

      else:
        raise ValueError("Filename must be valid .adf type")
    else:
      raise FileNotFoundError

  def exportData(self, **kwargs):
    r""" Exports measurement data for NSI2000 import

      Data will be exported to the measurement file's parent folder under the %basename% subfolder.
      Data files is created per frequency slice of the measurement.
      Data will be exported in a format compatible with NSI2000 import.
      Data will be exported as a .prm file containing measurement parameters and axis information.

      Parameters
      ----------
      path    : str
                folder which data will be stored
      **kwargs: dict
                prm file specific properties. Valid keyword arguments are: 

                probeDist: float: distance between probe aperture to rotation center [m] (antenna aperture instead of rotation for PNF)
                mre      : float: maximum radial extent of positioned antenna [m] (only for SNF and CNF)
                autWidth : float: AUT width [m]
                autHeight: float: AUT height [m]

      Abbreviations
      -------------
      PNF: planar nearfield
      CNF: cylindrical nearfield
      SNF: spherical nearfield
      AUT: antenna under test
    """
    expoPath = "%s"%(pathlib.Path.joinpath(pathlib.Path(self.filename).parent.resolve(), "%s"%self.basename))
    pathlib.Path(expoPath).mkdir(parents=True, exist_ok=True)
    
    if self.type in MeasurementType.PLANAR:    
      probeDist = kwargs.get("probeDist", 1.0)
      mre       = kwargs.get("mre", 1.0)
      autWidth  = kwargs.get("autWidth", 1.0)
      autHeight = kwargs.get("autHeight", 1.0)

      if type(probeDist) != float:
        raise TypeError("%s must be float"%probeDist)
      if type(mre) != float:
        raise TypeError("%s must be float"%mre)
      if type(autWidth) != float:
        raise TypeError("%s must be float"%autWidth)
      if type(autHeight) != float:
        raise TypeError("%s must be float"%autHeight)
      
      with open(os.path.join(self.folder, "%s.prm"%self.basename), '+w', encoding='utf-8') as file:
        file.write("PNF\n")
        file.write("%.3f, %.3f, %.3f, %.3f\n"%(probeDist, mre, autWidth, autHeight))
        if self.type == MeasurementType.PLANAR_XSCAN:
          file.write("%+.3f, %+.3f, %.3f, %d\n"%(self.axesValues[2][0], self.axesValues[2][-1], (self.axesValues[2][1]-self.axesValues[2][0]), self.scanSize))
          file.write("%+.3f, %+.3f, %.3f, %d\n"%(self.axesValues[1][0], self.axesValues[1][-1], (self.axesValues[1][1]-self.axesValues[1][0]), self.stepSize))
        else: # default MeasurementType.PLANAR_YSCAN
          file.write("%+.3f, %+.3f, %.3f, %d\n"%(self.axesValues[1][0], self.axesValues[1][-1], (self.axesValues[1][1]-self.axesValues[1][0]), self.stepSize))
          file.write("%+.3f, %+.3f, %.3f, %d\n"%(self.axesValues[2][0], self.axesValues[2][-1], (self.axesValues[2][1]-self.axesValues[2][0]), self.scanSize))
        file.writelines("%.6f, "%(self.axesValues[3][i]/1E9) for i in range(len(self.axesValues[3])-1))
        file.write("%.6f\n"%(self.axesValues[3][-1]/1E9))
        file.writelines("%s_%.0f.txt\n"%(self.basename, self.axesValues[3][i]/1E3) for i in range(len(self.axesValues[3])-1))
        file.write("%s_%.0f.txt"%(self.basename, self.axesValues[3][-1]/1E3))
        
      for i in range(len(self.axesValues[3])):
        with open(os.path.join(expoPath, "%s_%.0f.txt"%(self.basename, self.axesValues[3][i]/1E3)), '+w', encoding='utf-8') as file:
          file.write("# pol\t\tstep\t\tscan\t\treal\t\timag\n")
          for k in range(len(self.axesValues[0])):
            if self.type == MeasurementType.PLANAR_XSCAN:
              for m in range(len(self.axesValues[2])):
                file.writelines("%.3f\t\t%+.3f\t\t%+.3f\t\t%+.16f\t\t%+.16f\n"%(self.axesValues[0][k], self.axesValues[2][m], self.axesValues[1][l], self.data[k][l][m][i][0], self.data[k][l][m][i][1]) for l in range(len(self.axesValues[1])))
            else: # default MeasurementType.PLANAR_YSCAN
              for l in range(len(self.axesValues[1])):
                for m in range(len(self.axesValues[2])):
                  file.write("%.3f\t\t%+.3f\t\t%+.3f\t\t%+.16f\t\t%+.16f\n"%(self.axesValues[0][k], self.axesValues[1][l], self.axesValues[2][m], self.data[k][l][m][i][0], self.data[k][l][m][i][1]))
    
    elif self.type in MeasurementType.CYLINDIRICAL:    
      probeDist = kwargs.get("probeDist", 1.0)
      mre       = kwargs.get("mre", 1.0)
      autWidth  = kwargs.get("autWidth", 1.0)
      autHeight = kwargs.get("autHeight", 1.0)

      if type(probeDist) != float:
        raise TypeError("%s must be float"%probeDist)
      if type(mre) != float:
        raise TypeError("%s must be float"%mre)
      if type(autWidth) != float:
        raise TypeError("%s must be float"%autWidth)
      if type(autHeight) != float:
        raise TypeError("%s must be float"%autHeight)
      
      with open(os.path.join(self.folder, "%s.prm"%self.basename), '+w', encoding='utf-8') as file:
        file.write("CNF\n")
        file.write("%.3f, %.3f, %.3f, %.3f\n"%(probeDist, mre, autWidth, autHeight))
        if self.type == MeasurementType.CYLINDIRICAL_AZIMUTHSCAN:
          file.write("%+.3f, %+.3f, %.3f, %d\n"%(self.axesValues[2][0], self.axesValues[2][-1], (self.axesValues[2][1]-self.axesValues[2][0]), self.scanSize))
          file.write("%+.3f, %+.3f, %.3f, %d\n"%(self.axesValues[1][0], self.axesValues[1][-1], (self.axesValues[1][1]-self.axesValues[1][0]), self.stepSize))
        else: # default MeasurementType.CYLINDIRICAL_YSCAN
          file.write("%+.3f, %+.3f, %.3f, %d\n"%(self.axesValues[1][0], self.axesValues[1][-1], (self.axesValues[1][1]-self.axesValues[1][0]), self.stepSize))
          file.write("%+.3f, %+.3f, %.3f, %d\n"%(self.axesValues[2][0], self.axesValues[2][-1], (self.axesValues[2][1]-self.axesValues[2][0]), self.scanSize))
        for i in range(len(self.axesValues[3])-1):
          file.write("%.6f, "%(self.axesValues[3][i]/1E9))
        file.write("%.6f\n"%(self.axesValues[3][-1]/1E9))
        for i in range(len(self.axesValues[3])-1):
          file.write("%s_%.0f.txt\n"%(self.basename, self.axesValues[3][i]/1E3))
        file.write("%s_%.0f.txt"%(self.basename, self.axesValues[3][-1]/1E3))
        
      for i in range(len(self.axesValues[3])):
        with open(os.path.join(expoPath, "%s_%.0f.txt"%(self.basename, self.axesValues[3][i]/1E3)), '+w', encoding='utf-8') as file:
          file.write("# pol\t\tstep\t\tscan\t\treal\t\timag\n")
          for k in range(len(self.axesValues[0])):
            if self.type == MeasurementType.CYLINDIRICAL_AZIMUTHSCAN:
              for m in range(len(self.axesValues[2])):
                for l in range(len(self.axesValues[1])):
                  file.write("%.3f\t\t%+.3f\t\t%+.3f\t\t%+.16f\t\t%+.16f\n"%(self.axesValues[0][k], self.axesValues[2][m], self.axesValues[1][l], self.data[k][l][m][i][0], self.data[k][l][m][i][1]))
            else: # default MeasurementType.CYLINDIRICAL_YSCAN
              for l in range(len(self.axesValues[1])):
                for m in range(len(self.axesValues[2])):
                  file.write("%.3f\t\t%+.3f\t\t%+.3f\t\t%+.16f\t\t%+.16f\n"%(self.axesValues[0][k], self.axesValues[1][l], self.axesValues[2][m], self.data[k][l][m][i][0], self.data[k][l][m][i][1]))
                  
    elif self.type in MeasurementType.CUT_AZIMUTHSCAN:
      probeDist = kwargs.get("probeDist", 1.0)
      mre       = kwargs.get("mre", 1.0)
      autWidth  = kwargs.get("autWidth", 1.0)
      autHeight = kwargs.get("autHeight", 1.0)

      if type(probeDist) != float:
        raise TypeError("%s must be float"%probeDist)
      if type(mre) != float:
        raise TypeError("%s must be float"%mre)
      if type(autWidth) != float:
        raise TypeError("%s must be float"%autWidth)
      if type(autHeight) != float:
        raise TypeError("%s must be float"%autHeight)
      
      with open(os.path.join(self.folder, "%s.prm"%self.basename), '+w', encoding='utf-8') as file:
        file.write("CUT_Azimuth\n")
        file.write("%.3f, %.3f, %.3f, %.3f\n"%(probeDist, mre, autWidth, autHeight))
        file.write("%+.3f, %+.3f, %.3f, %d\n"%(self.axesValues[1][0], self.axesValues[1][-1], (self.axesValues[1][1]-self.axesValues[1][0]), self.scanSize))
        for i in range(len(self.axesValues[2])-1):
          file.write("%.6f, "%(self.axesValues[2][i]/1E9))
        file.write("%.6f\n"%(self.axesValues[2][-1]/1E9))
        for i in range(len(self.axesValues[2])-1):
          file.write("%s_%.0f.txt\n"%(self.basename, self.axesValues[2][i]/1E3))
        file.write("%s_%.0f.txt"%(self.basename, self.axesValues[2][-1]/1E3))
        
      # Create data files
      for i in range(len(self.axesValues[2])):
        with open(os.path.join(expoPath, "%s_%.0f.txt"%(self.basename, self.axesValues[2][i]/1E3)), '+w', encoding='utf-8') as file:
          file.write("# pol\t\tscan\t\treal\t\timag\n")
          for k in range(len(self.axesValues[0])):
            for l in range(len(self.axesValues[1])):
              file.write("%.3f\t\t%+.3f\t\t%+.16f\t\t%+.16f\n"%(self.axesValues[0][k], self.axesValues[1][l], self.data[k][l][i][0], self.data[k][l][i][1]))
    
                  
    elif self.type in MeasurementType.CUT_AZIMUTHSCAN_SINGLEPOL:
      probeDist = kwargs.get("probeDist", 1.0)
      mre       = kwargs.get("mre", 1.0)
      autWidth  = kwargs.get("autWidth", 1.0)
      autHeight = kwargs.get("autHeight", 1.0)

      if type(probeDist) != float:
        raise TypeError("%s must be float"%probeDist)
      if type(mre) != float:
        raise TypeError("%s must be float"%mre)
      if type(autWidth) != float:
        raise TypeError("%s must be float"%autWidth)
      if type(autHeight) != float:
        raise TypeError("%s must be float"%autHeight)
      

        
      # Create data files
      for i in range(len(self.axesValues[1])):
        with open(os.path.join(expoPath, "%s_%.0f.txt"%(self.basename, self.axesValues[1][i]/1E3)), '+w', encoding='utf-8') as file:
          file.write("# pol\t\tscan\t\treal\t\timag\n")
          for k in range(len(self.axesValues[0])):
            file.write("%.3f\t\t%+.16f\t\t%+.16f\n"%(self.axesValues[0][k], self.data[k][i][0], self.data[k][i][1]))
    
                  
    elif self.type in MeasurementType.CUT_YSCAN:
      probeDist = kwargs.get("probeDist", 1.0)
      mre       = kwargs.get("mre", 1.0)
      autWidth  = kwargs.get("autWidth", 1.0)
      autHeight = kwargs.get("autHeight", 1.0)

      if type(probeDist) != float:
        raise TypeError("%s must be float"%probeDist)
      if type(mre) != float:
        raise TypeError("%s must be float"%mre)
      if type(autWidth) != float:
        raise TypeError("%s must be float"%autWidth)
      if type(autHeight) != float:
        raise TypeError("%s must be float"%autHeight)
      
      with open(os.path.join(self.folder, "%s.prm"%self.basename), '+w', encoding='utf-8') as file:
        file.write("CUT_y\n")
        file.write("%.3f, %.3f, %.3f, %.3f\n"%(probeDist, mre, autWidth, autHeight))
        file.write("%+.3f, %+.3f, %.3f, %d\n"%(self.axesValues[1][0], self.axesValues[1][-1], (self.axesValues[1][1]-self.axesValues[1][0]), self.scanSize))
        for i in range(len(self.axesValues[2])-1):
          file.write("%.6f, "%(self.axesValues[2][i]/1E9))
        file.write("%.6f\n"%(self.axesValues[2][-1]/1E9))
        for i in range(len(self.axesValues[2])-1):
          file.write("%s_%.0f.txt\n"%(self.basename,self.axesValues[2][i]/1E3))
        file.write("%s_N%.0f.txt"%(self.basename, self.axesValues[2][-1]/1E3))
        
      # Create data files
      for i in range(len(self.axesValues[2])):
        with open(os.path.join(expoPath, "%s_%.0f.txt"%(self.basename, self.axesValues[2][i]/1E3)), '+w', encoding='utf-8') as file:
          file.write("# scan\t\treal\t\timag\n")
          for k in range(len(self.axesValues[0])):
            for l in range(len(self.axesValues[1])):
              file.write("%.3f\t\t%+.3f\t\t%+.16f\t\t%+.16f\n"%(self.axesValues[0][k], self.axesValues[1][l], self.data[k][l][i][0], self.data[k][l][i][1]))
    
    
    elif self.type in MeasurementType.CUT_AZIMUTHSCAN_FAKESTEP:    
      probeDist = kwargs.get("probeDist", 1.0)
      mre       = kwargs.get("mre", 1.0)
      autWidth  = kwargs.get("autWidth", 1.0)
      autHeight = kwargs.get("autHeight", 1.0)

      if type(probeDist) != float:
        raise TypeError("%s must be float"%probeDist)
      if type(mre) != float:
        raise TypeError("%s must be float"%mre)
      if type(autWidth) != float:
        raise TypeError("%s must be float"%autWidth)
      if type(autHeight) != float:
        raise TypeError("%s must be float"%autHeight)
      
      with open(os.path.join(self.folder, "%s.prm"%self.basename), '+w', encoding='utf-8') as file:
        file.write("CNF\n")
        file.write("%.3f, %.3f, %.3f, %.3f\n"%(probeDist, mre, autWidth, autHeight))
        if self.type == MeasurementType.CYLINDIRICAL_AZIMUTHSCAN:
          file.write("%+.3f, %+.3f, %.3f, %d\n"%(self.axesValues[2][0], self.axesValues[2][-1], (self.axesValues[2][1]-self.axesValues[2][0]), self.scanSize))
          file.write("%+.3f, %+.3f, %.3f, %d\n"%(self.axesValues[1][0], self.axesValues[1][-1], (self.axesValues[1][1]-self.axesValues[1][0]), self.stepSize))
        else: # default MeasurementType.CYLINDIRICAL_YSCAN
          file.write("%+.3f, %+.3f, %.3f, %d\n"%(self.axesValues[1][0], self.axesValues[1][-1], (self.axesValues[1][1]-self.axesValues[1][0]), self.stepSize))
          file.write("%+.3f, %+.3f, %.3f, %d\n"%(self.axesValues[2][0], self.axesValues[2][-1], (self.axesValues[2][1]-self.axesValues[2][0]), self.scanSize))
        for i in range(len(self.axesValues[3])-1):
          file.write("%.6f, "%(self.axesValues[3][i]/1E9))
        file.write("%.6f\n"%(self.axesValues[3][-1]/1E9))
        for i in range(len(self.axesValues[3])-1):
          file.write("%s_%.0f.txt\n"%(self.basename, self.axesValues[3][i]/1E3))
        file.write("%s_%.0f.txt"%(self.basename, self.axesValues[3][-1]/1E3))
        
      for i in range(len(self.axesValues[3])):
        with open(os.path.join(expoPath, "%s_%.0f.txt"%(self.basename, self.axesValues[3][i]/1E3)), '+w', encoding='utf-8') as file:
          file.write("# pol\t\tstep\t\tscan\t\treal\t\timag\n")
          for k in range(len(self.axesValues[0])):
            for l in range(len(self.axesValues[1])):
              for m in range(len(self.axesValues[2])):
                file.write("%.3f\t\t%+.3f\t\t%+.3f\t\t%+.16f\t\t%+.16f\n"%(self.axesValues[0][k], self.axesValues[1][l], self.axesValues[2][m], self.data[k][l][m][i][0], self.data[k][l][m][i][1]))
                  
    else:
      raise ValueError('Export to NSI for this type of measurement is not supported.')

  def importToNSI(self):
    r""" Import measurement to NSI2000
    """
    self.exportData()
    
    if self.type in MeasurementType.PLANAR or self.type in MeasurementType.CYLINDIRICAL:
      with open("C:\\NSI2000\\Script\\ImportNFDataTemplateV2.bas", 'r') as file:
        fileText = file.read()
        fileText = fileText.replace("<sParamFileName>", str(os.path.join(self.folder, "%s.prm"%self.basename)))

      scriptFile = os.path.join(self.folder, str(os.path.join(self.folder, "%s.bas"%self.basename)))
      with open(scriptFile, 'w') as file:
        file.write(fileText)
      shutil.copy(scriptFile, "C:\\NSI2000\\Script\\ImportNFDataCurrent.bas",)


      measurement = pynsi.Measurement(r'C:\NSI2000\Data\pla11.nsi')
      script      = pynsi.Script(measurement)
      script.RunScriptFile("C:\\NSI2000\\Script\\ImportNFDataCurrent.bas")


