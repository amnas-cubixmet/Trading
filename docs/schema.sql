CREATE TABLE archive(id integer primary key,at real,kind text,body text);

CREATE TABLE audit(at real,session text,event text,bar integer);

CREATE TABLE benchmarks(instrument text,received text,digest text,body text,primary key(instrument,received));

CREATE TABLE bulletin_issuers(bulletin integer primary key references bulletins(id),
            isin text not null, directory text not null, checked text not null);

CREATE TABLE bulletins(id integer primary key,source text,url text,title text,summary text,published text,retrieved text,code text,ref text,updated text,fingerprint text,verdict text,reason text,unique(source,url,published,fingerprint,code,updated));

CREATE TABLE company(instrument text,part text,retrieved text,body text,primary key(instrument,part,retrieved));

CREATE TABLE custom_scans(key text primary key,name text,formula text,created real);

CREATE TABLE cycles(name text primary key,at real,detail text);

CREATE TABLE daily(day text primary key,body text);

CREATE TABLE decisions(id integer primary key,at real, instrument text, exchange_time real,
            outcome text, equity integer, cash integer, qty integer, fees integer, drawdown real, order_id integer);

CREATE TABLE evidence(id integer primary key,body text);

CREATE TABLE forecasts(digest text,version text,body text,primary key(digest,version));

CREATE TABLE lab_options(id INTEGER PRIMARY KEY, auto INTEGER NOT NULL);

CREATE TABLE live(id integer primary key,body text);

CREATE TABLE markets(name text primary key,source text,digest text,bars text);

CREATE TABLE news(url text primary key,title text,published text,retrieved text);

CREATE TABLE notes(at real,session text,note text);

CREATE TABLE outcomes(instrument text,origin text,version text,body text,primary key(instrument,origin,version));

CREATE TABLE preferences(id integer primary key,at integer,name text,value integer);

CREATE TABLE research_trials(id integer primary key,at real,kind text,digest text,holding integer,outcome text,body text);

CREATE TABLE reviews(id integer primary key,day text,body text);

CREATE TABLE scan_inputs(digest text primary key,body text);

CREATE TABLE scan_runs(id integer primary key,rule text,exchange text,at real,day text,formula text,matches integer,covered integer,manifest text);

CREATE TABLE source_runs(id integer primary key,source text,at text,status text,
            received integer,confirmed integer,matched integer);

CREATE TABLE state(id integer primary key,body text);

CREATE TABLE studies(
          id INTEGER PRIMARY KEY, created REAL NOT NULL, started REAL, ended REAL,
          state TEXT NOT NULL, inputs TEXT NOT NULL, origin TEXT NOT NULL,
          output TEXT, problem TEXT);

CREATE TRIGGER frozen_actual before update on outcomes begin select raise(abort,'Frozen outcome'); end;

CREATE TRIGGER frozen_outlook before update on forecasts begin select raise(abort,'Frozen forecast'); end;

CREATE TRIGGER keep_actual before delete on outcomes begin select raise(abort,'Frozen outcome'); end;

CREATE TRIGGER keep_outlook before delete on forecasts begin select raise(abort,'Frozen forecast'); end;
