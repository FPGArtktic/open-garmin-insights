*** Settings ***
Documentation       ``query_sql``: one read-only SELECT over the person's own tables, and nothing else.
...
...                 The one tool whose input is a program. Each layer of the guard is tested on
...                 its own where it can be reached on its own: DuckDB's parser refusing anything
...                 but a SELECT, the walk refusing what it has not reviewed, the views that take
...                 the positions away, the read-only transaction, the Python client's variable
...                 scan switched off, and the three bounds on the answer. ADR 0021.

Library             OgiMcp
Library             Collections

Test Setup          Start The Mcp Application
Test Teardown       Stop The Mcp Application

Force Tags          mcp    query-sql


*** Variables ***
@{ANSWERED}
...                 SELECT sport, count(*) AS n, sum(distance_m) / 1000 AS km FROM activity GROUP BY sport HAVING count(*) > 0 ORDER BY n DESC LIMIT 5
...                 SELECT a.name, l.lap_index, l.avg_hr_bpm FROM activity a JOIN activity_lap l USING (activity_id) LEFT JOIN activity_hr_zone z ON z.activity_id = a.activity_id
...                 WITH w AS (SELECT date_trunc('week', local_date) AS wk, sum(duration_s) AS s FROM activity GROUP BY ALL) SELECT wk, s, avg(s) OVER (ORDER BY wk ROWS BETWEEN 3 PRECEDING AND CURRENT ROW) FROM w
...                 WITH RECURSIVE r(n) AS (SELECT 1 UNION ALL SELECT n + 1 FROM r WHERE n < 5) SELECT * FROM r
...                 SELECT CASE WHEN hr_bpm > 150 THEN 'hard' ELSE 'easy' END AS k, count(*) FILTER (WHERE hr_bpm IS NOT NULL) FROM activity_record GROUP BY 1
...                 SELECT lag(hr_bpm) OVER w, lead(hr_bpm) OVER w, row_number() OVER w, rank() OVER w, first_value(hr_bpm) OVER w FROM activity_record WINDOW w AS (ORDER BY elapsed_s)
...                 SELECT CAST(kcal AS DOUBLE), coalesce(kcal, 0), kcal BETWEEN 1 AND 3, kcal NOT BETWEEN 1 AND 3, kcal IS NULL, kcal <> 1, kcal != 2, kcal <= 3, kcal IS DISTINCT FROM 4 FROM activity
...                 SELECT name LIKE '%a%', name ILIKE 'A%', name || 'x', [1, 2, 3][1], [1, 2, 3][1:2], {'a': 1}.a, list_transform([1, 2], lambda x: x * 2), TRY_CAST('1' AS INTEGER) FROM activity
...                 SELECT * FROM (SELECT 1 AS x UNION ALL SELECT 2) t WHERE x IN (SELECT 1) OR x NOT IN (3, 4) OR EXISTS (SELECT 1)
...                 SELECT * FROM range(3)
...                 SELECT * FROM generate_series(1, 3)
...                 SELECT unnest([1, 2])
...                 SELECT x FROM (VALUES (1), (2)) v(x)
...                 SELECT DISTINCT ON (sport) sport, start_time FROM activity ORDER BY sport, start_time DESC NULLS LAST
...                 SELECT strftime(start_time, '%Y'), extract(year FROM start_time), date_diff('day', local_date, current_date), now() - INTERVAL 7 DAY FROM activity
...                 SELECT median(distance_m), quantile_cont(distance_m, 0.9), max(kcal) FROM activity GROUP BY ROLLUP (sport)
...                 SELECT * EXCLUDE (name) FROM activity
...                 FROM activity SELECT sport
...                 DESCRIBE activity
...                 SUMMARIZE food_item
...                 SELECT name, kcal_100g FROM food_item WHERE name ILIKE '%mistrz%'
@{POSITION_SPELLINGS}
...                 SELECT * FROM activity_record
...                 SELECT r FROM activity_record r
...                 SELECT to_json(r) FROM activity_record r
...                 SELECT COLUMNS('.*') FROM activity_record
...                 SELECT COLUMNS('lat.*|lon.*') FROM activity_record
...                 SELECT latitude, longitude FROM activity_record
...                 SELECT "LATITUDE" FROM activity_record
...                 SELECT activity_record.* FROM activity_record
...                 DESCRIBE activity_record
...                 SUMMARIZE activity_record
...                 SHOW activity_record
...                 WITH x AS (SELECT * FROM activity_record) SELECT * FROM x
...                 SELECT * FROM (SELECT * FROM activity_record) s
...                 SELECT * FROM main.activity_record
...                 SELECT * FROM memory.main.activity_record
...                 SELECT * FROM memory.activity_record
...                 SELECT * FROM temp.main.activity_record
...                 SELECT * FROM information_schema.columns
...                 SELECT * FROM duckdb_columns()
...                 SELECT * FROM histogram('memory.main.activity_record', latitude)
...                 SELECT * FROM histogram_values('memory.main.activity_record', longitude)
@{NOT_A_SELECT}
...                 COPY activity TO 'out.csv'
...                 ATTACH 'other.duckdb'
...                 PRAGMA version
...                 SET threads = 1
...                 INSERT INTO water_log (day, ml) VALUES (current_date, 1)
...                 UPDATE weight SET kg = 1
...                 DELETE FROM food_log
...                 CREATE TABLE x (a INTEGER)
...                 DROP TABLE activity
...                 EXPLAIN SELECT 1
...                 PIVOT activity ON sport USING count(*)
...                 CALL pragma_version()
...                 EXPORT DATABASE 'somewhere'


*** Test Cases ***
A Question In SQL Gets Columns And Rows
    [Tags]    smoke
    ${answer}=    Call Tool    query_sql    sql=SELECT sport, count(*) AS n FROM activity GROUP BY sport
    Should Not Be True    ${answer}[is_error]    msg=${answer}[text]
    Should Be Equal    ${answer}[structured][columns]    ${{ ["sport", "n"] }}
    Should Be Equal    ${answer}[structured][rows]    ${{ [["running", 1]] }}
    Should Be Equal As Integers    ${answer}[structured][row_count]    1
    Should Not Be True    ${answer}[structured][truncated]

The Analysis A Model Would Write Is Answered
    [Documentation]    Every construct the checker allows by name has to work, or the tool is
    ...    a refusal machine. A node type left off the list fails here first.
    FOR    ${sql}    IN    @{ANSWERED}
        ${answer}=    Call Tool    query_sql    sql=${sql}
        Should Not Be True    ${answer}[is_error]    msg=${sql} -> ${answer}[text]
    END

No Spelling Reaches A Position
    [Documentation]    The positions are physically absent from what the query sees, so a
    ...    star, a pattern, a whole row, a description and a CTE all come back without
    ...    them, and the names that would reach past the view are refused.
    [Tags]    smoke    privacy
    ${positions}=    The Seeded Positions
    Should Not Be Empty    ${positions}
    FOR    ${sql}    IN    @{POSITION_SPELLINGS}
        ${answer}=    Call Tool    query_sql    sql=${sql}
        # A refusal may repeat the name the query asked for; an answer may not carry it.
        IF    not ${answer}[is_error]
            ${carried}=    Evaluate    repr($answer["structured"]).lower()
            Should Not Contain    ${carried}    latitude    msg=${sql}
            Should Not Contain    ${carried}    longitude    msg=${sql}
        END
        FOR    ${value}    IN    @{positions}
            Should Not Contain    ${answer}[text]    ${value}    msg=${sql}
        END
    END

Every Column Named Like A Coordinate Is Hidden
    [Documentation]    The views hide what ``HIDDEN_COLUMNS`` lists. A migration that adds a
    ...    position somewhere else has to add it there too, and this is what says so.
    [Tags]    privacy
    ${visible}=    Coordinate Columns Left Visible
    Should Be Empty    ${visible}

No Column Number Reaches A Position Either
    [Tags]    privacy
    ${positions}=    The Seeded Positions
    FOR    ${number}    IN RANGE    1    16
        ${answer}=    Call Tool    query_sql    sql=SELECT #${number} FROM activity_record
        FOR    ${value}    IN    @{positions}
            Should Not Contain    ${answer}[text]    ${value}    msg=#${number}
        END
    END

The Screens Still See The Positions After A Query
    [Documentation]    The views live on a cursor of the query's own. Left on a thread's
    ...    shared cursor they would hide the route from the next request that thread served.
    [Tags]    privacy
    FOR    ${i}    IN RANGE    6
        Call Tool    query_sql    sql=SELECT * FROM activity_record
    END
    ${detail}=    Get Json    /api/activities/a-1
    Should Be True    ${detail}[has_route]
    ${tool}=    Call Tool    activity_detail    activity_id=a-1
    Should Be True    ${tool}[structured][has_route]
    ${positions}=    The Seeded Positions
    Should Not Be Empty    ${positions}

No File Can Be Read, Not Even The Garmin Tokens
    [Tags]    smoke    privacy
    ${file}=    A Garmin Token File
    TRY
        @{attempts}=    Create List
        ...    SELECT * FROM '${file}[path]'
        ...    SELECT * FROM "${file}[path]"
        ...    SELECT * FROM read_text('${file}[path]')
        ...    SELECT * FROM read_json_auto('${file}[path]')
        ...    SELECT * FROM read_csv('${file}[path]')
        ...    SELECT * FROM read_blob('${file}[path]')
        ...    SELECT * FROM glob('*')
        ...    SELECT * FROM query('SELECT 1')
        ...    SELECT * FROM query_table('activity')
        FOR    ${sql}    IN    @{attempts}
            ${answer}=    Call Tool    query_sql    sql=${sql}
            Should Be True    ${answer}[is_error]    msg=${sql}
            Should Not Contain    ${answer}[text]    ${file}[marker]    msg=${sql}
        END
    FINALLY
        Remove The Garmin Token File
    END

Only A Single SELECT Is Accepted
    FOR    ${sql}    IN    @{NOT_A_SELECT}
        ${answer}=    Call Tool    query_sql    sql=${sql}
        Should Be True    ${answer}[is_error]    msg=${sql}
    END
    ${two}=    Call Tool    query_sql    sql=SELECT 1; SELECT 2
    Should Contain    ${two}[text]    query_one_statement
    ${copy}=    Call Tool    query_sql    sql=COPY activity TO 'out.csv'
    Should Contain    ${copy}[text]    query_not_a_select

A Function With A Side Effect Or A View Of The Setup Is Refused
    @{refused}=    Create List
    ...    SELECT nextval('food_item_id_seq')
    ...    SELECT setval('food_item_id_seq', 99)
    ...    SELECT current_setting('temp_directory')
    ...    SELECT write_log('x')
    ...    SELECT * FROM duckdb_settings()
    ...    SELECT * FROM duckdb_tables()
    ...    SELECT main.abs(1)
    FOR    ${sql}    IN    @{refused}
        ${answer}=    Call Tool    query_sql    sql=${sql}
        Should Be True    ${answer}[is_error]    msg=${sql}
        Should Contain    ${answer}[text]    query_not_allowed    msg=${sql}
    END

Every Function DuckDB Marks As Having A Side Effect Is Refused, But A Reviewed Few
    [Documentation]    The rule is read from the installed DuckDB, so an upgrade that adds a
    ...    function with a side effect is refused by it without anyone listing the name.
    ${admitted}=    Side Effect Functions A Query May Call
    ${harmless}=    Harmless Side Effects
    FOR    ${name}    IN    @{admitted}
        Should Contain    ${harmless}    ${name}
    END
    Should Not Contain    ${admitted}    nextval

The Transaction Refuses A Write The Checker Did Not Stop
    [Documentation]    The second layer on its own: a write handed straight to the execution
    ...    step, with no checker in front of it, is refused by DuckDB.
    ${answer}=    A Write Past The Checker    SELECT nextval('food_item_id_seq')
    Should Start With    ${answer}    query_failed
    Should Contain    ${answer}    read-only

A Name Out Of Its CTE's Scope Does Not Reach A Python Variable
    [Documentation]    A CTE defined in one subquery is collected as a table name, so the
    ...    checker admits the same name used outside it. The binder then finds no table,
    ...    and DuckDB's Python client would look for a Python variable of that name;
    ...    it is switched off on the query's cursor, so the name is simply unknown.
    ${answer}=    Call Tool    query_sql
    ...    sql=SELECT * FROM (WITH cursor AS (SELECT 1 AS a) SELECT a FROM cursor) s, cursor
    Should Be True    ${answer}[is_error]
    Should Not Contain    ${answer}[text]    Python Object
    Should Contain    ${answer}[text]    does not exist

The Answer Is Cut At The Row Limit, And Says So
    ${answer}=    Call Tool    query_sql    sql=SELECT * FROM range(5000)
    Should Be Equal As Integers    ${answer}[structured][row_count]    100
    Should Be Equal    ${answer}[structured][truncated_by]    rows
    ${seven}=    Call Tool    query_sql    sql=SELECT * FROM range(5000)    limit=7
    Should Be Equal As Integers    ${seven}[structured][row_count]    7
    ${exact}=    Call Tool    query_sql    sql=SELECT * FROM range(7)    limit=7
    Should Not Be True    ${exact}[structured][truncated]

One Huge Row Is Cut By Size
    ${answer}=    Call Tool    query_sql
    ...    sql=SELECT string_agg(repeat('x', 1000), ',') FROM range(1000)
    Should Not Be True    ${answer}[is_error]    msg=${answer}[text]
    Should Be Equal    ${answer}[structured][truncated_by]    bytes
    ${size}=    Get Length    ${answer}[text]
    Should Be True    ${size} < 300000

A Runaway Query Is Stopped
    [Tags]    slow
    ${answer}=    Call Tool    query_sql    sql=SELECT count(*) FROM range(100000000000) a
    Should Be True    ${answer}[is_error]
    Should Contain    ${answer}[text]    query_timeout
    ${after}=    Call Tool    query_sql    sql=SELECT 1 AS one
    Should Not Be True    ${after}[is_error]    msg=${after}[text]

A Second Query While One Runs Is Refused, Not Queued
    [Tags]    slow
    ${answers}=    Two Queries At Once
    Should Be Equal    ${answers}[second]    query_busy
    Should Be Equal    ${answers}[first]    query_timeout

Values JSON Cannot Spell Are Written As It Can
    ${answer}=    Call Tool    query_sql
    ...    sql=SELECT 'nan'::DOUBLE AS n, 'inf'::DOUBLE AS i, INTERVAL 3 MINUTE AS d, uuid() IS NOT NULL AS u, DATE '2026-12-20' AS day
    Should Not Be True    ${answer}[is_error]    msg=${answer}[text]
    Should Be Equal    ${answer}[structured][rows][0]    ${{ [None, None, 180.0, True, "2026-12-20"] }}

An Empty Or Overlong Query Is Refused Before It Is Read
    ${long}=    Evaluate    "SELECT 1" + " " * 4000
    ${answer}=    Call Tool    query_sql    sql=${long}
    Should Be True    ${answer}[is_error]
    ${blank}=    Call Tool    query_sql    sql=${SPACE}
    Should Be True    ${blank}[is_error]
