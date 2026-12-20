"""Generate the offline Android Ramadan calendar from the website's month table."""
from pathlib import Path
import runpy
import sys
from datetime import date

cal = runpy.run_path(str(Path(__file__).resolve().parents[1]/'app/services/hijri_calendar.py'))
with open(sys.argv[1], 'w') as out:
    out.write('package tr.com.cagrivakti.widget;\nimport java.time.LocalDate;\n')
    out.write('final class Ramadan { static int day(LocalDate date){\n')
    for start in cal['_STARTS'][:-1]:
        year, month, _ = cal['lookup_hijri'](start)
        if month == 9:
            end = cal['lookup_gregorian'](year, 10, 1)
            first, stop = ((d - date(1970, 1, 1)).days for d in (start, end))
            out.write(f'if(date.toEpochDay()>={first} && date.toEpochDay()<{stop}) return (int)(date.toEpochDay()-{first}+1);\n')
    out.write('return 0; }}\n')
