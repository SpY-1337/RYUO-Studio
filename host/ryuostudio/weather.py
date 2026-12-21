"""Bounded forecast acquisition, independent of the hardware sensor workers."""
import copy
import hashlib
import json
import math
import re
import threading
import time
from http.client import HTTPException
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener
from .settings import validate_location

MAX_AGE_MS = 45 * 60 * 1000
MAX_BYTES = 128 * 1024
WEATHER_CODES = {0,1,2,3,45,48,51,53,55,56,57,61,63,65,66,67,71,73,75,77,80,81,82,85,86,95,96,97,99}
HOSTS = {'api.open-meteo.com','geocoding-api.open-meteo.com','api.postcodes.io'}
_network_slots = threading.BoundedSemaphore(2)


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise ValueError('Weather provider redirects are not supported')


def fetch_json(url, timeout=5):
    parsed=urlsplit(url)
    if parsed.scheme!='https' or parsed.hostname not in HOSTS or parsed.port not in (None,443) or parsed.username or parsed.password:
        raise ValueError('Unsupported weather provider')
    if type(timeout) not in (int,float) or not math.isfinite(timeout) or not 0<timeout<=5:raise ValueError('Invalid weather deadline')
    if not _network_slots.acquire(blocking=False):raise TimeoutError('Weather network is busy. Try again.')
    deadline=time.monotonic()+timeout;finished=threading.Event();cancelled=threading.Event();result={}
    def retrieve():
        try:
            if cancelled.is_set():raise TimeoutError('Weather request timed out')
            request=Request(url,headers={'User-Agent':'RYUO-Studio/0.1.6 (personal weather display)','Accept':'application/json'})
            with build_opener(NoRedirect()).open(request,timeout=max(.001,deadline-time.monotonic())) as response:
                raw=bytearray()
                while True:
                    if cancelled.is_set() or time.monotonic()>=deadline:raise TimeoutError('Weather request timed out')
                    chunk=response.read1(min(8192,MAX_BYTES+1-len(raw)))
                    if not chunk:break
                    raw.extend(chunk)
                    if len(raw)>MAX_BYTES:raise ValueError('Weather response was too large')
            data=json.loads(raw.decode('utf-8'))
            if not isinstance(data,dict) or data.get('error'):raise ValueError('Weather provider returned an error')
            result['data']=data
        except Exception as error:result['error']=error
        finally:_network_slots.release();finished.set()
    # DNS, headers and slow chunks all share one caller deadline. At most two
    # daemon workers can remain in a stalled OS/network operation; never queue
    # more work behind them, and never hold application shutdown for them.
    threading.Thread(target=retrieve,daemon=True).start()
    if not finished.wait(max(0,deadline-time.monotonic())) or time.monotonic()>deadline:
        cancelled.set();raise TimeoutError('Weather request timed out')
    if 'error' in result:raise result['error']
    return result['data']


def location_key(location):
    if location is None:return None
    validate_location(location)
    return hashlib.sha256(json.dumps(location,sort_keys=True,separators=(',',':'),ensure_ascii=False).encode()).hexdigest()[:20]


def number(value, low, high):
    if type(value) not in (int,float) or not math.isfinite(value) or not low<=value<=high:
        raise ValueError('Weather reading is invalid')
    return value


def normalize_forecast(record, now):
    if not isinstance(record,dict) or any(not isinstance(record.get(key),dict) for key in ('current','current_units','daily','daily_units')):
        raise ValueError('Weather provider returned an invalid object')
    current=record['current'];units=record['current_units'];daily=record['daily'];daily_units=record['daily_units']
    expected={'temperature_2m':'°C','apparent_temperature':'°C','relative_humidity_2m':'%',
              'weather_code':'wmo code','wind_speed_10m':'km/h'}
    if any(units.get(key)!=unit for key,unit in expected.items()) or any(daily_units.get(key)!='°C' for key in ('temperature_2m_max','temperature_2m_min')):
        raise ValueError('Weather units do not match the requested readings')
    observed=number(current['time'],0,now+300)*1000
    if now*1000-observed>MAX_AGE_MS:raise ValueError('Weather forecast is too old')
    code=current['weather_code'];day=current['is_day']
    if type(code) is not int or code not in WEATHER_CODES or type(day) is not int or day not in (0,1):
        raise ValueError('Unknown weather condition')
    high=number(daily['temperature_2m_max'][0],-100,80);low=number(daily['temperature_2m_min'][0],-100,80)
    if low>high:raise ValueError('Weather daily range is invalid')
    values=dict(temperatureC=number(current['temperature_2m'],-100,80),
                feelsLikeC=number(current['apparent_temperature'],-120,100),
                humidityPct=number(current['relative_humidity_2m'],0,100),
                windKph=number(current['wind_speed_10m'],0,500),highC=high,lowC=low,
                weatherCode=code,isDay=bool(day))
    return values,observed


def weather_visible(settings):
    layout=settings.get('layout',{})
    return settings['scene']=='weather' or (any(w.get('type')=='weather' for w in layout.get('widgets',[])) if layout.get('mode')=='custom' else settings['side']=='weather' and settings['widgets']['side'])


class WeatherSource:
    def __init__(self, settings, fetch_json=fetch_json, clock=time.monotonic, wall_clock=time.time,appearance=None):
        self.settings=settings;self.fetch=fetch_json;self.clock=clock;self.wall_clock=wall_clock
        self.appearance=appearance
        self._lock=threading.RLock();self._key=None;self._packet={};self._next=0
        self._acquired=0;self._base_age=0;self._refresh=0;self._search_cache={}

    def target(self):
        record=self.settings.snapshot();settings=record['settings']
        visible=weather_visible(settings)
        if self.appearance is not None:visible=visible or weather_visible(self.appearance(record)['settings'])
        if not visible:return 'OFF',None
        location=settings['weather']['location']
        return ('LOADING',location) if location else ('NOT_CONFIGURED',None)

    def empty(self, status, location, error=None):
        return dict(schemaVersion=1,status=status,locationKey=location_key(location),
                    location=copy.deepcopy(location),
                    locationName=location['name'] if location else None,
                    timezone=location['timezone'] if location else None,
                    data=None,ageMs=None,observedAtMs=None,error=error,
                    provider='Open-Meteo',attribution='Weather data by Open-Meteo.com')

    def snapshot(self):
        status,location=self.target();key=location_key(location)
        with self._lock:
            if status!='LOADING' or key!=self._key or not self._packet:return self.empty(status,location)
            result=copy.deepcopy(self._packet)
            if result['status']=='LIVE':
                result['ageMs']=max(0,self._base_age+(self.clock()-self._acquired)*1000)
                if result['ageMs']>MAX_AGE_MS:result.update(status='STALE',data=None,error='Weather is out of date. Refresh to try again.')
            return result

    def refresh(self):
        with self._lock:self._next=0;self._refresh+=1

    def step(self):
        status,location=self.target();key=location_key(location);now=self.clock()
        with self._lock:
            if status!='LOADING':
                self._key=key;self._packet=self.empty(status,location);self._next=0;return
            if key!=self._key:
                self._key=key;self._packet=self.empty('LOADING',location);self._next=0
            if now<self._next:return
            self._next=now+60;refresh=self._refresh
        params=dict(latitude=location['latitude'],longitude=location['longitude'],
                    current='temperature_2m,apparent_temperature,relative_humidity_2m,weather_code,is_day,wind_speed_10m',
                    daily='temperature_2m_max,temperature_2m_min',temperature_unit='celsius',wind_speed_unit='kmh',
                    timezone=location['timezone'],timeformat='unixtime',forecast_days=1)
        try:
            record=self.fetch('https://api.open-meteo.com/v1/forecast?'+urlencode(params))
            values,observed=normalize_forecast(record,self.wall_clock())
            packet=self.empty('LIVE',location);packet.update(data=values,observedAtMs=observed)
            base_age=max(0,self.wall_clock()*1000-observed);interval=600
        except (ValueError,KeyError,TypeError,IndexError,OSError,URLError,TimeoutError,HTTPException):
            packet=self.empty('UNAVAILABLE',location,'Weather service unavailable. Retrying in one minute.');base_age=0;interval=60
        current_status,current_location=self.target()
        with self._lock:
            if current_status!='LOADING' or location_key(current_location)!=key:
                self._key=None;self._packet={};self._next=0;return
            self._packet=packet;self._acquired=self.clock();self._base_age=base_age
            self._next=self._acquired+interval if refresh==self._refresh else 0

    def run(self, stop):
        while not stop.is_set():
            self.step()
            stop.wait(.5)

    def search(self, query):
        if not isinstance(query,str) or any(ord(c)<32 for c in query) or not 2<=len(query.strip())<=100:
            raise ValueError('Enter a town, city or full UK postcode (2–100 characters).')
        query=query.strip();cache_key=query.casefold()
        with self._lock:
            cached=self._search_cache.get(cache_key)
            if cached and self.clock()-cached[0]<300:return copy.deepcopy(cached[1])
        postcode=re.sub(r'\s+','',query).upper()
        try:
            if re.fullmatch(r'(?:GIR0AA|[A-Z]{1,2}\d[A-Z\d]?\d[A-Z]{2})',postcode):
                record=self.fetch('https://api.postcodes.io/postcodes/'+postcode)
                result=record.get('result')
                candidates=[] if not isinstance(result,dict) else [dict(name=result.get('admin_district') or result.get('parish') or postcode,
                    region=result.get('country') or '',country='United Kingdom',latitude=result.get('latitude'),longitude=result.get('longitude'),timezone='Europe/London')]
            else:
                record=self.fetch('https://geocoding-api.open-meteo.com/v1/search?'+urlencode(dict(name=query,count=5,language='en',format='json')))
                candidates=[dict(name=r.get('name'),region=r.get('admin1') or '',country=r.get('country') or '',
                    latitude=r.get('latitude'),longitude=r.get('longitude'),timezone=r.get('timezone')) for r in record.get('results',[]) if isinstance(r,dict)]
            locations=[]
            for candidate in candidates:
                try:validate_location(candidate)
                except ValueError:continue
                locations.append(candidate)
        except HTTPError as error:
            if error.code==404:return []
            raise ValueError('Location service unavailable. Try again.') from error
        except (OSError,URLError,TimeoutError,KeyError,TypeError,HTTPException) as error:
            raise ValueError('Location service unavailable. Try again.') from error
        with self._lock:
            if len(self._search_cache)>=20:self._search_cache.pop(next(iter(self._search_cache)))
            self._search_cache[cache_key]=(self.clock(),copy.deepcopy(locations))
        return locations
