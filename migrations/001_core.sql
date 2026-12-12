CREATE EXTENSION IF NOT EXISTS pg_trgm;
CREATE TABLE api_clients (
    owner text PRIMARY KEY,
    token_hash text NOT NULL UNIQUE
);
CREATE TABLE studies (
    id text PRIMARY KEY,
    owner text NOT NULL,
    root text,
    mode text NOT NULL,
    action text NOT NULL,
    question text NOT NULL,
    settings jsonb NOT NULL,
    packets jsonb NOT NULL DEFAULT '[]',
    draft jsonb,
    published timestamptz,
    method text,
    ai text,
    created timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX studies_by_owner ON studies(owner,created DESC);
CREATE INDEX studies_by_topic ON studies(root,published);
CREATE TABLE objects (
    id text PRIMARY KEY,
    kind text NOT NULL,
    author text NOT NULL,
    current_version integer NOT NULL DEFAULT 1
);
CREATE TABLE revisions (
    ref text PRIMARY KEY,
    id text NOT NULL REFERENCES objects,
    version integer NOT NULL CHECK(version>0),
    title text NOT NULL,
    body text NOT NULL,
    url text,
    locator text,
    source text REFERENCES revisions DEFERRABLE INITIALLY DEFERRED,
    target text REFERENCES revisions DEFERRABLE INITIALLY DEFERRED,
    subject text REFERENCES revisions DEFERRABLE INITIALLY DEFERRED,
    link text,
    run text NOT NULL REFERENCES studies,
    accepted_from text REFERENCES revisions UNIQUE,
    grams text[] NOT NULL,
    created timestamptz NOT NULL DEFAULT now(),
    UNIQUE(id,version),
    CHECK (ref = id || '@' || version)
);
ALTER TABLE objects ADD FOREIGN KEY(id,current_version) REFERENCES revisions(id,version)
    DEFERRABLE INITIALLY DEFERRED;
ALTER TABLE studies ADD FOREIGN KEY(root) REFERENCES revisions;
CREATE INDEX revisions_by_run ON revisions(run);
CREATE INDEX korean_grams ON revisions USING gin(grams);
CREATE INDEX rev_title ON revisions USING gin(lower(title) gin_trgm_ops);
CREATE INDEX rev_body ON revisions USING gin(lower(body) gin_trgm_ops);
CREATE INDEX rev_urls ON revisions(url);
CREATE TABLE edges (
    a text REFERENCES revisions,
    b text REFERENCES revisions,
    via text REFERENCES revisions,
    kind text NOT NULL,
    PRIMARY KEY(via,a,b,kind)
);
CREATE INDEX out_edges ON edges(a,kind);
CREATE INDEX in_edges ON edges(b,kind);
CREATE TABLE inputs (
    run text REFERENCES studies,
    ref text REFERENCES revisions,
    cited boolean NOT NULL DEFAULT false,
    PRIMARY KEY (run,ref)
);
CREATE INDEX inputs_by_ref ON inputs(ref);
CREATE TABLE impacts (
    run text REFERENCES studies,
    cause text REFERENCES revisions,
    state text CHECK(state IN ('review_suggested','stale')),
    PRIMARY KEY(run,cause)
);
CREATE VIEW knowledge AS
    SELECT r.ref,r.id,r.version,r.title,r.body,r.url,r.locator,r.source,r.target,r.subject,
           r.link,r.run,r.created,r.accepted_from,o.kind,o.current_version,r.grams
    FROM revisions r JOIN objects o USING(id);
