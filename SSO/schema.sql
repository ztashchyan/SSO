
USE SSO_database;


CREATE TABLE login_events (
    id              INT IDENTITY(1,1)   PRIMARY KEY,
    user_id         NVARCHAR(64)        NOT NULL,
    timestamp       DATETIMEOFFSET      NOT NULL DEFAULT SYSDATETIMEOFFSET(),
    ip_address      NVARCHAR(45),
    country         NVARCHAR(64),
    city            NVARCHAR(64),
    device_id       NVARCHAR(128),
    os              NVARCHAR(32),
    browser         NVARCHAR(32),
    login_success   BIT                 NOT NULL DEFAULT 1,
    auth_method     NVARCHAR(32)
);

CREATE INDEX idx_login_events_user_id   ON login_events (user_id);
CREATE INDEX idx_login_events_timestamp ON login_events (timestamp DESC);
CREATE INDEX idx_login_events_ip        ON login_events (ip_address);


CREATE TABLE user_profiles (
    user_id                 NVARCHAR(64)    PRIMARY KEY,
    avg_login_hour          FLOAT,
    std_login_hour          FLOAT           DEFAULT 1.0,
    last_login_ts           DATETIMEOFFSET,
    last_5_ips              NVARCHAR(MAX),
    ip_history              NVARCHAR(MAX),
    country                 NVARCHAR(64),
    city                    NVARCHAR(64),
    device                  NVARCHAR(128),
    os                      NVARCHAR(32),
    browser                 NVARCHAR(32),
    country_change_count    INT             DEFAULT 0,
    city_counts             NVARCHAR(MAX),
    device_counts           NVARCHAR(MAX),
    os_counts               NVARCHAR(MAX),
    browser_counts          NVARCHAR(MAX),
    failed_login_count      INT             DEFAULT 0,
    created_at              DATETIMEOFFSET  DEFAULT SYSDATETIMEOFFSET(),
    updated_at              DATETIMEOFFSET  DEFAULT SYSDATETIMEOFFSET()
);



CREATE TABLE feature_vectors (
    id                      INT IDENTITY(1,1)   PRIMARY KEY,
    login_event_id          INT                 REFERENCES login_events(id),
    user_id                 NVARCHAR(64)        NOT NULL,
    computed_at             DATETIMEOFFSET      DEFAULT SYSDATETIMEOFFSET(),

    -- Time features
    is_night                SMALLINT,
    is_weekend              SMALLINT,
    day_of_week             SMALLINT,
    login_hour_zscore       FLOAT,
    time_since_last_login   FLOAT,

    -- IP features
    is_new_ip               SMALLINT,
    ip_risk_score           FLOAT,

    -- Location features
    is_new_country          SMALLINT,
    is_new_city             SMALLINT,

    -- Device features
    is_new_device           SMALLINT,
    os_encoded              INT,
    os_is_new               SMALLINT,
    browser_encoded         INT,
    browser_is_new          SMALLINT,

    -- Behaviour features
    failed_logins_last_5min INT,
    auth_method_encoded     INT,
    impossible_travel       SMALLINT
);

CREATE INDEX idx_feature_vectors_user_id    ON feature_vectors (user_id);
CREATE INDEX idx_feature_vectors_computed_at ON feature_vectors (computed_at DESC);


CREATE TABLE risk_decisions (
    id              INT IDENTITY(1,1)   PRIMARY KEY,
    login_event_id  INT                 REFERENCES login_events(id),
    user_id         NVARCHAR(64)        NOT NULL,
    risk_score      FLOAT               NOT NULL,
    decision        NVARCHAR(16)        NOT NULL
                    CHECK (decision IN ('allow', 'block')),
    reason          NVARCHAR(256),
    scored_at       DATETIMEOFFSET      DEFAULT SYSDATETIMEOFFSET(),
    model_version   NVARCHAR(32)        DEFAULT 'v1'
);

CREATE INDEX idx_risk_decisions_user_id   ON risk_decisions (user_id);
CREATE INDEX idx_risk_decisions_scored_at ON risk_decisions (scored_at DESC);


-- ── Table 5: model_registry ───────────────────────────────────────────────────
CREATE TABLE model_registry (
    id              INT IDENTITY(1,1)   PRIMARY KEY,
    version         NVARCHAR(32)        UNIQUE NOT NULL,
    trained_at      DATETIMEOFFSET      DEFAULT SYSDATETIMEOFFSET(),
    file_path       NVARCHAR(512)       NOT NULL,
    contamination   FLOAT,
    n_estimators    INT,
    training_events INT,
    notes           NVARCHAR(MAX),
    is_active       BIT                 DEFAULT 0
);


