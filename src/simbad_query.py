import io
import xml.etree.ElementTree as ET
import requests
import requests.adapters
import urllib3.util
#import astropy.io.votable
#import pandas as pd
import random

from common_types import QueryCriteriaResult

_word_dictionary: tuple[str] = (
    "astrometric", "almonach", "album", "j200", "quasar", "stellar",
    "query", "database", "work", "cojunction", "star", "catalogue",
    "red", "violet", "white", "purple", "cardinal", "alizarine", "bright",
    "nebulae", "galaxy", "junstions"
)

_simbad_mean_ecliptic_vot_fields: tuple[str, ...] = (
    "COO(ECL;d;l)", "COO(ECL;d;b)"
)
_simbad_output_mean_ecliptic_lon: str = "RA_ECL_d_l"
_simbad_output_mean_ecliptic_lat: str = "DEC_ECL_d_l"

class Simbad():
    '''
        Query astrometric data from Simbad
    '''
    url: str = 'http://simbad.u-strasbg.fr/simbad/sim-script'
    votable_name: str = "vot1"
    data_separator: str = "::data::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::"
    
    def __init__(self, timeout: int=5000, n_retry: int = 25):
        self.timeout = timeout
        self.retry_session: urllib3.util.Retry = urllib3.util.Retry(
            total=n_retry,
            backoff_factor=1,
            status_forcelist=(500, 502, 503, 504), ###!!
            raise_on_status=True
        )
        self.vot_fields: list[str] = [
            'MAIN_ID', 'RA(d)', 'DEC(d)' #, 'COO(ECL;d;l)', 'COO(ECL;d;b)'
        ]
        self.header: dict[str, str] = {
            "User-Agent": (
                #"astroquery/0.4.7 Python/3.11.4 (Darwin) python-requests/2.31.0"
                "Mozilla 5.0/Chromium 15.9.09.334. "
                #"Astro junctions (Sun & Static objects): "
                #"User-Agent": 
                " ".join(random.choices(_word_dictionary, k=5))
            )
        }

    def make_prefix(self) -> str:
        string_fields: str = "\n".join(self.vot_fields)
        return f"""votable {self.votable_name} {{
        {string_fields}
        }}
        """
    
    def query_criteria(self, criteria: str) -> tuple[QueryCriteriaResult, int]:
        #list[dict[str, str]]: #pd.DataFrame:
        prefix: str = self.make_prefix()
        query_string = (
            #f"set frame ECL\n"
            #f";with tab\n" ###
            f"{prefix}\n votable open {self.votable_name}\n"
            #f"{prefix}\n text open {self.votable_name}\n"
            f"query sample {criteria}\n votable close"
            #f"query sample {criteria}\n text close"
        )
        data: dict[str, str] = {"script": query_string}
        adapter: requests.adapters.HTTPAdapter = requests.adapters.HTTPAdapter(
            max_retries=self.retry_session
        )
        session: requests.Session = requests.Session()
        session.mount("http://", adapter)
        session.mount("https://", adapter)
        res: requests.Response = requests.get(
            self.url, params=data, timeout=self.timeout, headers=self.header
        )
        return self.parse_queried(res.text)
        #df: pd.DataFrame = self.parse_queried(res.text)
        #df = df.sort_values("RA_d", ascending=True)
        #return df.to_dict(orient="records")
        
        
    def query_object(self, object_name: str) -> tuple[QueryCriteriaResult, int]:
        #list[dict[str, str]]: #pd.DataFrame:
        prefix: str = self.make_prefix()
        query_string = (
            f"set frame ECL\n"
            #f";with tab\n" ###
            f"{prefix}\n votable open {self.votable_name}\n"
            #f"{prefix}\n text open {self.votable_name}\n"
            f"query id {object_name}\n votable close"
            #f"query sample {criteria}\n text close"
        )
        data: dict[str, str] = {"script": query_string}
        adapter: requests.adapters.HTTPAdapter = requests.adapters.HTTPAdapter(
            max_retries=self.retry_session
        )
        session: requests.Session = requests.Session()
        session.mount("http://", adapter)
        session.mount("https://", adapter)
        res: requests.Response = requests.get(
            self.url, params=data, timeout=self.timeout, headers=self.header
        )
        return self.parse_queried(res.text)
    
    def query_object_ids(self, name: str) -> dict[str, str]:
        query_string = (
            #f"""set frame ECL  | %COO(ECL;d0.6;CP)"
            f"""
            format object f1 "%IDLIST[%-30*\\n]"
            query id {name}
            format display f1"""
        )
        data: dict[str, str] = {"script": query_string}
        adapter: requests.adapters.HTTPAdapter = requests.adapters.HTTPAdapter(
            max_retries=self.retry_session
        )
        session: requests.Session = requests.Session()
        session.mount("http://", adapter)
        session.mount("https://", adapter)
        res: requests.Response = requests.get(
            self.url, params=data, timeout=self.timeout, headers=self.header
        )
        return self.parse_queried_ids(res.text)
    
    def add_vot_field(self, field: str) -> None:
        if field in self.vot_fields:
            print(f"{field} : duplicate; ignoring")
            return
        self.vot_fields.append(field)
        
    def add_vot_fields(self, fields: list[str]|tuple[str, ...]) -> None:
        field: str
        for field in set(fields):
            self.add_vot_field(field)
    
    def delete_vot_field(self, field: str) -> None:
        if field not in self.vot_fields:
            print(f"{field} : absent; ignoring")
            return
        self.vot_fields.remove(field)
        
    def delete_vot_fields(self, fields: list[str]|tuple[str, ...]) -> None:
        field: str
        for field in set(fields):
            self.delete_vot_field(field)
    
    def parse_queried(self, res: str) -> tuple[QueryCriteriaResult, int]:
        _, res = res.split(self.data_separator, 1)
        res = res.lstrip()
        root: ET.Element = ET.fromstring(res)
        columns: list[str] = []
        field: ET.Element
        for field in root.iter():
            if not field.tag.endswith("FIELD"):
                continue
            columns.append(field.attrib["name"])
        colname: str
        result: QueryCriteriaResult = dict(
            (colname, []) for colname in columns
        )
        for field in root.iter():
            if not field.tag.endswith("TR"):
                continue
            value: str
            row: list[str] = []
            td: ET.Element
            for td in field:
                value: str = ""
                if td.text is not None:
                    value = td.text.strip()
                row.append(value)
            for colname, value in zip(columns, row):
                result[colname].append(value)
        lengthes_result: list[int] = list(
            len(vals) for vals in result.values()
        )
        n_results: int = lengthes_result[0]
        nval: int
        for nval in lengthes_result:
            assert nval == n_results
        return result, n_results
        #df2 = pd.DataFrame(rows, columns=columns)
        #df: pd.DataFrame = astropy.io.votable.parse(
        #    io.BytesIO(res.encode("utf-8"))
        #).get_first_table().to_table().to_pandas()
        #for colname in ("RA_d", "DEC_d"):
        #    df2[colname] = df2[colname].astype(float)
        #    diff = (df[colname] - df2[colname]).abs().sum()    
        #    assert diff / len(df) < 1e-5
        #return df2
    
    def parse_queried_ids(self, res: str) -> list[str]:
        _, res = res.split(self.data_separator, 1)
        res = res.lstrip()
        res_list: list[str] = res.split('\n')
        result: list[str] = []
        s: str
        for s in res_list:
            s = s.rstrip()
            if len(s) > 0:
                result.append(s)
        return result
        
if __name__ == '__main__':

    crit: str = "cat in (hip) & ra > 7.5 & ra < 7.75"
    custom_simbad: Simbad = Simbad()
    custom_simbad.add_vot_fields(['flux(V)', 'id(ngc)'])
    resp: pd.DataFrame = custom_simbad.query_criteria(crit)
    print(resp)

    resp2: list[str] = custom_simbad.query_object_ids('HD 107259')
    print(resp2)
