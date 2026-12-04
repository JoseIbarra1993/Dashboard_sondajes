-- =========================================================
--  Control de avance de sondajes  ·  Esquema SQLite
-- =========================================================

-- Meta diaria (metros) para cada día de la semana de perforación
CREATE TABLE IF NOT EXISTS meta_diaria (
    dia        INTEGER PRIMARY KEY CHECK (dia BETWEEN 1 AND 7),
    meta_m     REAL    NOT NULL
);

INSERT OR IGNORE INTO meta_diaria (dia, meta_m) VALUES
    (1, 35), (2, 70), (3, 70), (4, 70), (5, 70), (6, 70), (7, 35);

-- Registro de sondajes: una fila = un sondaje en su semana (días 1 a 7)
CREATE TABLE IF NOT EXISTS sondajes (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    sondaje      TEXT    NOT NULL,
    proyecto     TEXT    NOT NULL,
    inicio_pozo  DATE    NOT NULL,   -- fecha del día 1
    fin_pozo     DATE,               -- fecha de término (vacía si sigue en curso)
    dia1 REAL DEFAULT 0, dia2 REAL DEFAULT 0, dia3 REAL DEFAULT 0,
    dia4 REAL DEFAULT 0, dia5 REAL DEFAULT 0, dia6 REAL DEFAULT 0,
    dia7 REAL DEFAULT 0,
    creado_en    TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- ---------------------------------------------------------
-- Vista diaria: "despivota" los 7 días y calcula la fecha real
-- de cada día y su % de cumplimiento contra la meta.
-- ---------------------------------------------------------
DROP VIEW IF EXISTS v_avance_diario;
CREATE VIEW v_avance_diario AS
WITH dias AS (
    SELECT id, sondaje, proyecto, inicio_pozo, 1 AS dia, dia1 AS avance_m FROM sondajes UNION ALL
    SELECT id, sondaje, proyecto, inicio_pozo, 2, dia2 FROM sondajes UNION ALL
    SELECT id, sondaje, proyecto, inicio_pozo, 3, dia3 FROM sondajes UNION ALL
    SELECT id, sondaje, proyecto, inicio_pozo, 4, dia4 FROM sondajes UNION ALL
    SELECT id, sondaje, proyecto, inicio_pozo, 5, dia5 FROM sondajes UNION ALL
    SELECT id, sondaje, proyecto, inicio_pozo, 6, dia6 FROM sondajes UNION ALL
    SELECT id, sondaje, proyecto, inicio_pozo, 7, dia7 FROM sondajes
)
SELECT d.id, d.sondaje, d.proyecto, d.dia,
       date(d.inicio_pozo, '+' || (d.dia - 1) || ' days') AS fecha,
       COALESCE(d.avance_m, 0)                              AS avance_m,
       m.meta_m,
       ROUND(100.0 * COALESCE(d.avance_m, 0) / m.meta_m, 1) AS pct_cumplimiento
FROM dias d
JOIN meta_diaria m ON m.dia = d.dia;

-- ---------------------------------------------------------
-- Vista semanal: total de la semana vs meta semanal (420 m)
-- ---------------------------------------------------------
DROP VIEW IF EXISTS v_avance_semanal;
CREATE VIEW v_avance_semanal AS
SELECT s.id, s.sondaje, s.proyecto, s.inicio_pozo, s.fin_pozo,
       s.dia1, s.dia2, s.dia3, s.dia4, s.dia5, s.dia6, s.dia7,
       (COALESCE(s.dia1,0)+COALESCE(s.dia2,0)+COALESCE(s.dia3,0)+COALESCE(s.dia4,0)
        +COALESCE(s.dia5,0)+COALESCE(s.dia6,0)+COALESCE(s.dia7,0))              AS total_m,
       (SELECT SUM(meta_m) FROM meta_diaria)                                      AS meta_semana_m,
       ROUND(100.0 * (COALESCE(s.dia1,0)+COALESCE(s.dia2,0)+COALESCE(s.dia3,0)+COALESCE(s.dia4,0)
        +COALESCE(s.dia5,0)+COALESCE(s.dia6,0)+COALESCE(s.dia7,0))
        / (SELECT SUM(meta_m) FROM meta_diaria), 1)                                AS pct_semana
FROM sondajes s;

-- ---------------------------------------------------------
-- Vista mensual: agrupa por mes calendario real de cada día,
-- proyecto y sondaje (una semana que cruza de mes se reparte bien).
-- ---------------------------------------------------------
DROP VIEW IF EXISTS v_avance_mensual;
CREATE VIEW v_avance_mensual AS
SELECT strftime('%Y-%m', fecha)                       AS mes,
       proyecto,
       sondaje,
       COUNT(*)                                       AS dias_registrados,
       SUM(avance_m)                                  AS avance_m,
       SUM(meta_m)                                    AS meta_m,
       ROUND(100.0 * SUM(avance_m) / SUM(meta_m), 1)  AS pct_cumplimiento
FROM v_avance_diario
WHERE fecha <= date('now', 'localtime') OR avance_m > 0   -- no contar días futuros
GROUP BY mes, proyecto, sondaje;
