CREATE TABLE archive(id integer primary key,at real,kind text,body text);

CREATE TABLE audit(at real,session text,event text,bar integer);

CREATE TABLE decisions(id integer primary key,at real, instrument text, exchange_time real,
            outcome text, equity integer, cash integer, qty integer, fees integer, drawdown real, order_id integer);

CREATE TABLE lab_options(id INTEGER PRIMARY KEY, auto INTEGER NOT NULL);

CREATE TABLE live(id integer primary key,body text);

CREATE TABLE markets(name text primary key,source text,digest text,bars text);

CREATE TABLE news(url text primary key,title text,published text,retrieved text);

CREATE TABLE notes(at real,session text,note text);

CREATE TABLE state(id integer primary key,body text);

CREATE TABLE studies(
          id INTEGER PRIMARY KEY, created REAL NOT NULL, started REAL, ended REAL,
          state TEXT NOT NULL, inputs TEXT NOT NULL, origin TEXT NOT NULL,
          output TEXT, problem TEXT);
