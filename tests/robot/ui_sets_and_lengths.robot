*** Settings ***
Documentation       A gym session's sets and a pool swim's lengths, seen in a real browser.
...
...                 The importer, the analytics and the endpoints are covered by
...                 `sets_and_lengths.robot`. What they cannot show is what a person is told:
...                 which figures are the watch's and which are the athlete's, that a session
...                 with no load has no volume rather than a volume of zero, that a pool swim
...                 reads per 100 and keeps its pool in the unit it was built in, and why a set
...                 or a length is flagged.
...
...                 The database also holds sessions imported before sets and lengths were
...                 kept, which is how every such session imported earlier looks. Bringing the
...                 same file in again fills them in, and since a duplicate otherwise reads
...                 "Already here" and changes nothing, the line under the label is the only
...                 place the athlete learns that this one did.
...
...                 Needs a browser: `uv run rfbrowser init` once per machine. Tagged `ui`.

Library             Browser    timeout=20s
Library             OgiProcess
Library             OgiSetsAndLengths
Library             OperatingSystem
Library             Collections

Resource            interface.resource

Force Tags          ui    sets-and-lengths

Suite Setup         Start On Gym And Pool Sessions
Suite Teardown      Run Keywords    Close Browser    ALL    AND    Stop The Application Process
Test Setup          The Application Is In English And Metric


*** Variables ***
${FILLED_IN}        Its sets or pool lengths were missing, and have been added
${SHOTS}            ${CURDIR}/../../build/robot/screenshots
${IMAGES}           ${CURDIR}/../../docs/images


*** Test Cases ***
Uploading A Gym Session Again Fills In Its Sets And Says So
    [Tags]    smoke    import
    Open The Data Screen
    Upload    ${SEEDED}[gym]
    ${labels}=    Outcomes On Screen    import-results
    Lists Should Be Equal    ${labels}    ${{ ["Already here"] }}
    ${details}=    Details On Screen    import-results
    Lists Should Be Equal    ${details}    ${{ [$FILLED_IN] }}
    ...    msg=the upload filled in the sets and did not say so
    ${history}=    Get Text    [data-testid="history-table"]
    Should Contain    ${history}    ${FILLED_IN}
    ...    msg=the import history does not record that the sets were filled in
    Upload    ${SEEDED}[gym]
    ${again}=    Details On Screen    import-results
    Should Be Empty    ${again}
    ...    msg=a further upload that added nothing still claims to have added something

Reading A Pool Swim From The Watch Folder Fills In Its Lengths And Says So
    [Tags]    import    watch
    Open The Data Screen
    Import The Folder    ${SEEDED}[pool_folder]
    ${labels}=    Outcomes On Screen    watch-results
    Lists Should Be Equal    ${labels}    ${{ ["Already here"] }}
    ${details}=    Details On Screen    watch-results
    Lists Should Be Equal    ${details}    ${{ [$FILLED_IN] }}
    ...    msg=the watch import filled in the lengths and did not say so
    Import The Folder    ${SEEDED}[pool_folder]
    ${again}=    Details On Screen    watch-results
    Should Be Empty    ${again}
    ...    msg=a further import that added nothing still claims to have added something


A Gym Session Shows The Watch's Sets And Says Which Figures Are Whose
    [Documentation]    Reps and times are the watch's; the one load in the file is marked as
    ...    the watch's; the exercise is the athlete's to name, and the watch's array is shown
    ...    as a guess beside it. A set of 20 reps in 3.5 s says why it looks impossible.
    [Tags]    smoke
    Open The Activity    ${SEEDED}[gym_kept_id]
    ${header}=    Get Text    main h2 >> nth=0
    ${badge}=    Get Text    main .sport >> nth=0
    Should Be Equal    ${badge}    Strength
    ...    msg=a gym session is still named after the FIT sport "training"
    ${rows}=    Get Element Count    [data-testid="strength-table"] tbody tr
    Should Be Equal As Integers    ${rows}    7
    ${table}=    Get Text    [data-testid="strength-table"]
    Should Contain    ${table}    the watch suggested: curl, bench press
    Should Contain    ${table}    from the watch
    Should Contain    ${table}    reps a second, above 2
    ${labels}=    Stat Labels    strength-panel
    Should Contain    ${labels}    Volume
    ${panel}=    Get Text    [data-testid="strength-panel"]
    Should Contain    ${panel}    320
    Should Contain    ${panel}    2 sets look impossible

A Session With No Load Has No Volume, Not A Volume Of Zero
    [Tags]    smoke
    Open The Activity    ${SEEDED}[gym_unloaded_id]
    Wait For Elements State    [data-testid="strength-no-volume"]    visible
    ${labels}=    Stat Labels    strength-panel
    Should Contain    ${labels}    Reps
    ...    msg=the labels could not be read, so their absence below would prove nothing
    Should Not Contain    ${labels}    Volume
    ...    msg=a session without a single load shows a volume figure

The Athlete Names A Set And Gives It A Load, And Both Survive A Reload
    Open The Activity    ${SEEDED}[gym_kept_id]
    Click    button[aria-label="Change set 2"]
    Fill Text    [data-testid="strength-exercise"]    Bench press
    Fill Text    [data-testid="strength-load"]    50
    Click    [data-testid="strength-save"]
    Wait For Elements State    [data-testid="strength-edit"]    detached
    ${table}=    Get Text    [data-testid="strength-table"]
    Should Contain    ${table}    Bench press
    Should Contain    ${table}    entered
    ${panel}=    Get Text    [data-testid="strength-panel"]
    Should Contain    ${panel}    1,220
    ...    msg=the volume did not take the new load: 320 kg plus 50 kg x 18 reps is 1,220
    Open The Activity    ${SEEDED}[gym_kept_id]
    ${again}=    Get Text    [data-testid="strength-table"]
    Should Contain    ${again}    Bench press
    ${sets}=    Sets From The Server    ${SEEDED}[gym_kept_id]
    Should Be Equal As Numbers    ${sets}[2][load_kg]    50
    Should Be Equal    ${sets}[2][exercise_label]    Bench press

A Load Saved Untouched In Pounds Stays The Kilograms It Was
    [Documentation]    50 kg reads as 110.23 lb. Converting that back would store 50.0000
    ...    and a little, and every save would move it again; an untouched field sends the
    ...    stored kilograms instead.
    Open The Activity    ${SEEDED}[gym_kept_id]
    Click    button[aria-label="Change set 3"]
    Fill Text    [data-testid="strength-load"]    50
    Click    [data-testid="strength-save"]
    Wait For Elements State    [data-testid="strength-edit"]    detached
    ${response}=    Put The Settings    ${BASE}    units=imperial
    Open The Activity    ${SEEDED}[gym_kept_id]
    Click    button[aria-label="Change set 3"]
    ${shown}=    Get Property    [data-testid="strength-load"]    value
    Should Be Equal    ${shown}    110.23
    Click    [data-testid="strength-save"]
    Wait For Elements State    [data-testid="strength-edit"]    detached
    ${sets}=    Sets From The Server    ${SEEDED}[gym_kept_id]
    Should Be Equal    ${sets}[4][load_kg]    ${50.0}
    ...    msg=saving an untouched field in pounds changed the stored load

A Pool Swim Reads Per 100 Metres, Length By Length And Stroke By Stroke
    [Tags]    smoke
    Open The Activity    ${SEEDED}[pool_kept_id]
    ${panel}=    Get Text    [data-testid="pool-panel"]
    Should Contain    ${panel}    /100 m
    Should Contain    ${panel}    25 m pool it was told
    Should Contain    ${panel}    2 lengths do not fit
    Wait For Elements State    [data-testid="pool-count-differs"]    visible
    ${strokes}=    Get Element Count    [data-testid="pool-by-stroke"] tbody tr
    Should Be Equal As Integers    ${strokes}    2
    ...    msg=freestyle and breaststroke were averaged into one
    ${rows}=    Get Element Count    [data-testid="pool-table"] tbody tr
    Should Be Equal As Integers    ${rows}    8
    ${table}=    Get Text    [data-testid="pool-table"]
    Should Contain    ${table}    Rest

A Flagged Length Is Left Out, And Counted Again
    Open The Activity    ${SEEDED}[pool_kept_id]
    ${offered}=    Get Element Count    [data-testid="pool-toggle"]
    Should Be Equal As Integers    ${offered}    2
    ...    msg=leaving a length out is offered on lengths nothing is wrong with
    Click    [data-testid="pool-toggle"] >> nth=0
    Get Text    [data-testid="pool-panel"]    contains    1 length is left out of every figure
    ${lengths}=    Lengths From The Server    ${SEEDED}[pool_kept_id]
    Should Be True    ${lengths}[4][excluded]
    Click    [data-testid="pool-toggle"] >> nth=0
    Get Text    [data-testid="pool-panel"]    not contains    left out of every figure
    ${again}=    Lengths From The Server    ${SEEDED}[pool_kept_id]
    Should Not Be True    ${again}[4][excluded]

An Imperial Interface Keeps A Metre Pool In Metres And Reads Per 100 Yards
    ${response}=    Put The Settings    ${BASE}    units=imperial
    Open The Activity    ${SEEDED}[pool_kept_id]
    ${panel}=    Get Text    [data-testid="pool-panel"]
    Should Contain    ${panel}    /100 yd
    Should Contain    ${panel}    25 m pool it was told
    ...    msg=the pool was converted with the display setting; it is a property of the pool

A Session Imported Before Sets Were Kept Says How To Get Them
    Open The Activity    ${SEEDED}[gym_missing_id]
    Wait For Elements State    [data-testid="strength-missing"]    visible
    ${link}=    Get Attribute    [data-testid="strength-missing"] a    href
    Should Be Equal    ${link}    /data

Polish Reads As Polish, Plurals Included
    Open The Activity    ${SEEDED}[gym_kept_id]    pl
    ${badge}=    Get Text    main .sport >> nth=0
    Should Be Equal    ${badge}    Trening siłowy
    ${panel}=    Get Text    [data-testid="strength-panel"]
    Should Contain    ${panel}    Serie
    Should Contain    ${panel}    2 serie wyglądają na niemożliwe
    Should Contain    ${panel}    zegarek podpowiadał
    Open The Activity    ${SEEDED}[pool_kept_id]    pl
    ${pool}=    Get Text    [data-testid="pool-panel"]
    Should Contain    ${pool}    2 długości nie pasują
    Should Contain    ${pool}    Kraul

Screenshots For Design Review
    [Documentation]    Both screens in light and dark, both languages, 1366, 1280 and 768 wide,
    ...    none of them scrolling sideways. The guide's images are the light English and Polish
    ...    panels at 1366.
    [Tags]    screenshots
    The Gym Session Is In The State The Guide Shows
    FOR    ${key}    IN    gym_kept    pool_kept
        FOR    ${language}    IN    en    pl
            FOR    ${width}    IN    1366    1280    768
                FOR    ${theme}    IN    light    dark
                    Open The Activity    ${SEEDED}[${key}_id]    ${language}    ${width}
                    ${current}=    Get Attribute    html    data-theme
                    IF    "${current}" != "${theme}"
                        Click    button[data-testid="theme-toggle"]
                    END
                    Sleep    200ms
                    Take Screenshot
                    ...    ${SHOTS}/sets-${key}-${theme}-${language}-${width}    fullPage=${True}
                    IF    "${theme}" == "light" and ${width} == 1366
                        # The guide shows the panel itself, not the charts below it.
                        ${panel}=    Set Variable If    "${key}" == "gym_kept"    strength    pool
                        Take Screenshot    filename=${IMAGES}/${panel}-${language}.png
                        ...    selector=[data-testid="${panel}-panel"]
                    END
                    ${page}=    Evaluate JavaScript    ${None}
                    ...    () => document.documentElement.scrollWidth - window.innerWidth
                    Should Be True    ${page} <= 0
                    ...    msg=the ${key} screen scrolls sideways at ${width} px in ${language}: ${page} px
                END
            END
        END
    END

*** Keywords ***
Start On Gym And Pool Sessions
    ${dir}=    Join Path    ${TEMPDIR}    ogi-ui-sets
    Remove Directory    ${dir}    recursive=${True}
    ${files}=    Join Path    ${TEMPDIR}    ogi-ui-sets-files
    Remove Directory    ${files}    recursive=${True}
    ${seeded}=    A Data Folder With Gym And Pool Sessions    ${dir}    ${files}
    Set Suite Variable    ${SEEDED}    ${seeded}
    Start The Application As A Process    ${dir}
    ${url}=    Get Base Url
    Set Suite Variable    ${BASE}    ${url}
    New Browser    ${BROWSER}    headless=${True}

Open The Data Screen
    [Arguments]    ${language}=en    ${width}=1366
    New Context    viewport={'width': ${width}, 'height': 1000}
    New Page    ${BASE}/data
    Wait For Elements State    [data-testid="drop-zone"]    visible
    Select Options By    select[data-testid="language-select"]    value    ${language}
    Wait For Elements State    [data-testid="drop-zone"]    visible

Upload
    [Arguments]    @{paths}
    Upload File By Selector    [data-testid="file-input"]    @{paths}
    Wait For Elements State    [data-testid="import-tally"]    visible    timeout=20s

Import The Folder
    [Arguments]    ${path}
    Fill Text    input[data-testid="watch-folder"]    ${path}
    Click    button[data-testid="watch-import"]
    Wait For Elements State    [data-testid="watch-tally"]    visible    timeout=20s

Outcomes On Screen
    [Arguments]    ${list}
    ${labels}=    Evaluate JavaScript    ${None}
    ...    () => [...document.querySelectorAll('[data-testid="${list}"] li .badge')]
    ...        .map((badge) => badge.textContent.trim())
    RETURN    ${labels}

Details On Screen
    [Documentation]    The line under each outcome, which is the importer's own reason for it.
    [Arguments]    ${list}
    ${details}=    Evaluate JavaScript    ${None}
    ...    () => [...document.querySelectorAll('[data-testid="${list}"] li .detail')]
    ...        .map((line) => line.textContent.trim())
    RETURN    ${details}

Open The Activity
    [Arguments]    ${id}    ${language}=en    ${width}=1366
    New Context    viewport={'width': ${width}, 'height': 1000}
    New Page    ${BASE}/activities/${id}
    Wait For Elements State    main .sport >> nth=0    visible
    Select Options By    select[data-testid="language-select"]    value    ${language}
    Wait For Elements State    main .sport >> nth=0    visible

The Gym Session Is In The State The Guide Shows
    [Documentation]    Other tests edit this session, so without this the guide's picture would
    ...    depend on which of them ran first. Every set is cleared, then the second is named
    ...    and given 50 kg, leaving the third set's 40 kg as the watch recorded it: one load
    ...    entered and one from the watch, as the guide's text describes.
    New Context    viewport={'width': 1366, 'height': 1000}
    New Page    ${BASE}/
    ${volume}=    Evaluate JavaScript    ${None}
    ...    async () => {
    ...      const url = '/api/activities/${SEEDED}[gym_kept_id]/sets'
    ...      const put = (index, body) => fetch(url + '/' + index, {
    ...        method: 'PUT',
    ...        headers: { 'content-type': 'application/json' },
    ...        body: JSON.stringify(body),
    ...      })
    ...      const { sets } = await (await fetch(url)).json()
    ...      for (const item of sets) {
    ...        await put(item.set_index, { exercise_label: null, load_kg: null, excluded: false })
    ...      }
    ...      const active = sets.filter((item) => item.set_type === 'active')
    ...      await put(active[1].set_index, { exercise_label: 'Bench press', load_kg: 50, excluded: false })
    ...      return (await (await fetch(url)).json()).summary.volume_kg
    ...    }
    Should Be Equal As Numbers    ${volume}    1220
    ...    msg=50 kg x 18 entered plus the watch's 40 kg x 8 is 1 220 kg

Sets From The Server
    [Documentation]    What the server holds, asked by the page itself, so the check does not
    ...    rest on what the screen chose to show.
    [Arguments]    ${id}
    ${answer}=    Evaluate JavaScript    ${None}
    ...    async () => (await (await fetch('/api/activities/${id}/sets')).json()).sets
    RETURN    ${answer}

Lengths From The Server
    [Arguments]    ${id}
    ${answer}=    Evaluate JavaScript    ${None}
    ...    async () => (await (await fetch('/api/activities/${id}/lengths')).json()).lengths
    RETURN    ${answer}

Stat Labels
    [Documentation]    The labels of a panel's figures as written, not as styled: they are
    ...    set in capitals on screen, which is what `innerText` would return.
    [Arguments]    ${panel}
    ${labels}=    Evaluate JavaScript    ${None}
    ...    () => [...document.querySelectorAll('[data-testid="${panel}"] dl dt')]
    ...        .map((label) => label.textContent.trim())
    RETURN    ${labels}
