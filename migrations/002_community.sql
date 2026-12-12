CREATE TABLE members (
    id text PRIMARY KEY,
    username text NOT NULL UNIQUE,
    salt bytea NOT NULL,
    password_hash bytea NOT NULL,
    moderator boolean NOT NULL DEFAULT false,
    created timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE member_sessions (
    digest text PRIMARY KEY,
    member text NOT NULL REFERENCES members,
    expires timestamptz NOT NULL
);
CREATE INDEX member_sessions_expiry ON member_sessions(expires);
CREATE TABLE daily_usage (
    day date NOT NULL,
    scope text NOT NULL,
    calls integer NOT NULL,
    bytes integer NOT NULL,
    PRIMARY KEY(day, scope)
);
ALTER TABLE revisions ADD COLUMN review text NOT NULL DEFAULT 'pending'
    CHECK (review IN ('pending','reviewed','hidden'));
CREATE TABLE reports (
    ref text REFERENCES revisions,
    reporter text REFERENCES members,
    reason text NOT NULL,
    created timestamptz NOT NULL DEFAULT now(),
    resolved timestamptz,
    PRIMARY KEY(ref,reporter)
);
CREATE TABLE review_log (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    ref text NOT NULL REFERENCES revisions,
    reviewer text NOT NULL REFERENCES members,
    action text NOT NULL CHECK(action IN ('reviewed','pending','hidden','dismiss')),
    reason text NOT NULL,
    created timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX review_log_by_ref ON review_log(ref,id DESC);
CREATE OR REPLACE VIEW knowledge AS
    SELECT r.ref,r.id,r.version,r.title,r.body,r.url,r.locator,r.source,r.target,r.subject,
           r.link,r.run,r.created,r.accepted_from,o.kind,o.current_version,r.grams,r.review
    FROM revisions r JOIN objects o USING(id) WHERE r.review <> 'hidden';

-- The reference, both endpoints and their connecting assertion are separate checks.
CREATE VIEW visible_edges AS
    SELECT e.*, v.review AS review,
      (v.review='reviewed' AND a.review='reviewed' AND b.review='reviewed'
       AND v.version=v.current_version AND a.version=a.current_version AND b.version=b.current_version
       AND e.kind NOT IN ('duplicate_candidate','supersedes','proposes')) AS reusable
    FROM edges e JOIN knowledge a ON a.ref=e.a JOIN knowledge b ON b.ref=e.b
    JOIN knowledge v ON v.ref=e.via;
CREATE VIEW visible_impacts AS
    SELECT i.* FROM impacts i JOIN knowledge k ON k.ref=i.cause
    WHERE i.state='stale' OR k.review='reviewed';
