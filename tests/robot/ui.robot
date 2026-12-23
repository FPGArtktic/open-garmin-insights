*** Settings ***
Documentation       The interface, clicked through in a real browser.
...
...                 Robot drives Chromium through the Browser library (Playwright underneath)
...                 against the built frontend served by the real application, so these tests
...                 exercise the same files a user is served. They also produce the review
...                 screenshots.
...
...                 Needs a browser: `uv run rfbrowser init` once per machine. Tagged `ui` so a
...                 machine without one can run `--exclude ui`.

Library             Browser    timeout=20s
Library             OgiProcess
Library             OperatingSystem
Library             Collections

Resource            interface.resource

Force Tags          ui

Suite Setup         Start The Served Application
Suite Teardown      Run Keywords    Close Browser    ALL    AND    Stop The Application Process
Test Setup          The Application Is In English And Metric


*** Variables ***
${SHOTS}            ${CURDIR}/../../build/robot/screenshots


*** Keywords ***
Start The Served Application
    [Documentation]    Serve the built frontend from the real application on a throwaway database.
    ${dir}=    Join Path    ${TEMPDIR}    ogi-ui
    Remove Directory    ${dir}    recursive=${True}
    Start The Application As A Process    ${dir}
    ${url}=    Get Base Url
    Set Suite Variable    ${BASE}    ${url}
    New Browser    ${BROWSER}    headless=${True}

Open The Application
    [Arguments]    ${path}=/    ${width}=1280    ${height}=900
    New Context    viewport={'width': ${width}, 'height': ${height}}
    New Page    ${BASE}${path}
    Wait For Elements State    nav    visible

Resource Hosts On The Page
    [Documentation]    Every URL the browser actually fetched, as hostnames.
    ${hosts}=    Evaluate JavaScript    ${None}
    ...    () => [...new Set(performance.getEntriesByType('resource').map(r => new URL(r.name).host))]
    RETURN    ${hosts}


*** Test Cases ***
The Interface Loads From The Application Itself
    [Tags]    smoke
    Open The Application
    Get Title    ==    Open Garmin Insights
    Get Element States    nav    contains    visible

Nothing Is Fetched From The Internet
    [Documentation]    Hard constraint: no CDN. Fonts, icons and scripts are bundled, so the only
    ...    host the page may contact is the application itself. This is checked in a
    ...    real browser rather than by reading the source.
    [Tags]    smoke    offline    privacy
    Open The Application    /dev/components
    ${hosts}=    Resource Hosts On The Page
    ${expected}=    Evaluate    "${BASE}".split("//")[1]
    FOR    ${host}    IN    @{hosts}
        Should Be Equal    ${host}    ${expected}
        ...    msg=The page fetched something from ${host}; everything must be bundled
    END

Every Navigation Item Opens Its Screen
    [Documentation]    Each screen is a lazily loaded route, so a broken import only shows here.
    [Tags]    smoke    navigation
    Open The Application
    FOR    ${name}    IN    Activities    Recovery    Nutrition    Body weight    Charts    Assistant    Data    Settings
        Click    nav >> a >> text="${name}"
        Get Text    h1    ==    ${name}
        Get Element States    nav >> a[aria-current="page"]    contains    visible
    END

A Deep Link Opens The Right Screen
    [Documentation]    The backend serves index.html for any unknown path, so a bookmarked screen
    ...    has to work on a cold load, not only after clicking.
    [Tags]    smoke    navigation
    Open The Application    /dev/components
    Get Text    h1    ==    Components
    Get Element States    h2 >> text="Buttons"    contains    visible

Switching To Polish Translates The Interface
    [Tags]    smoke    i18n
    Open The Application
    Select Options By    select[data-testid="language-select"]    value    pl
    Get Text    nav >> a[aria-current="page"]    ==    Przegląd
    Get Attribute    html    lang    ==    pl
    Get Element States    text="Aktywności"    contains    visible
    Select Options By    select[data-testid="language-select"]    value    en
    Get Text    nav >> a[aria-current="page"]    ==    Overview

Polish Numbers Use A Decimal Comma
    [Documentation]    Formatting goes through Intl for the active locale, so Polish must show
    ...    10,40 and not 10.40.
    [Tags]    smoke    i18n
    Open The Application    /dev/components
    Select Options By    select[data-testid="language-select"]    value    pl
    ${table}=    Get Text    table >> nth=0
    Should Contain    ${table}    10,40    msg=Polish did not use a decimal comma

Polish Picks The Right Plural Form
    [Documentation]    "4 aktywności" is few in Polish; a naive number-plus-noun would print
    ...    "4 aktywność". The count comes from Intl.PluralRules.
    [Tags]    smoke    i18n
    Open The Application    /dev/components
    Select Options By    select[data-testid="language-select"]    value    pl
    Get Element States    text="4 aktywności"    contains    visible

The Theme Can Be Switched And Is Remembered
    [Tags]    smoke    theme
    Open The Application
    ${before}=    Get Attribute    html    data-theme
    Click    button[data-testid="theme-toggle"]
    ${after}=    Get Attribute    html    data-theme
    Should Not Be Equal    ${before}    ${after}
    Reload
    Wait For Elements State    nav    visible
    ${persisted}=    Get Attribute    html    data-theme
    Should Be Equal    ${persisted}    ${after}    msg=The theme was forgotten on reload

Keyboard Users Can Reach The Navigation And See Where They Are
    [Documentation]    Full keyboard navigation and a visible focus ring are required, so the
    ...    focused element must be a real control with an outline.
    [Tags]    smoke    accessibility
    Open The Application
    Keyboard Key    press    Tab
    Keyboard Key    press    Tab
    ${tag}=    Evaluate JavaScript    ${None}    () => document.activeElement.tagName
    Should Be True    "${tag}" in ("A", "BUTTON", "SELECT", "INPUT")
    ...    msg=Tab landed on ${tag}, which is not an interactive control
    ${outline}=    Evaluate JavaScript    ${None}
    ...    () => getComputedStyle(document.activeElement).outlineStyle
    Should Not Be Equal    ${outline}    none    msg=The focused control showed no focus ring

Every Icon Only Control Has A Name
    [Documentation]    An icon button with no accessible name is unusable with a screen reader.
    [Tags]    accessibility
    Open The Application
    ${unnamed}=    Evaluate JavaScript    ${None}
    ...    () => [...document.querySelectorAll('button, select')]
    ...      .filter(el => !(el.textContent.trim() || el.getAttribute('aria-label') ||
    ...                      el.getAttribute('title'))).length
    Should Be Equal As Integers    ${unnamed}    0

The Gallery Renders Every Component Without A Console Error
    [Tags]    smoke    design
    Open The Application    /dev/components
    FOR    ${section}    IN    Buttons    Stat row    Table    Badges    Form controls    Progress and rings    Colours
        Get Element States    h2 >> text="${section}"    contains    visible
    END
    ${log}=    Get Console Log    full=${True}
    ${errors}=    Evaluate    [e.get("text", "") for e in $log if e.get("type") == "error"]
    Should Be Empty    ${errors}    msg=The gallery logged a console error

The Gallery Shows Every Icon The Set Declares
    [Documentation]    The gallery is the one place every shared component has to appear, and the
    ...    icon set is the part of it most likely to drift: the names live in `icon-names.ts`,
    ...    the drawings in `Icon.svelte` and the gallery in a third file. A hand-written list in
    ...    the gallery went three names stale the first time the set grew, and nothing failed.
    ...
    ...    The declared names are read from their own file; what they are compared against is the
    ...    list a browser rendered, so a name that is declared but draws nothing is caught too.
    [Tags]    smoke    design
    Open The Application    /dev/components
    ${declared}=    The Icon Set Declares
    ${shown}=    Evaluate JavaScript    ${None}
    ...    () => [...document.querySelectorAll('ul.icons li code')].map(el => el.textContent)
    Should Be Equal    ${shown}    ${declared}
    ...    msg=The gallery does not show the icon set the frontend declares
    # `childElementCount`, not `innerHTML`: Svelte leaves a comment anchor where an `{#if}`
    # chain matched nothing, so `innerHTML` is never the empty string and this check passed with
    # an icon whose drawing had been deleted. Measured, by deleting one.
    ${undrawn}=    Evaluate JavaScript    ${None}
    ...    () => [...document.querySelectorAll('ul.icons li svg')]
    ...      .filter(svg => svg.childElementCount === 0).length
    Should Be Equal As Integers    ${undrawn}    0
    ...    msg=An icon the gallery lists was rendered with nothing in it

Screenshots For Design Review
    [Documentation]    Light and dark, English and Polish, at 1366 px - the reference laptop -
    ...    as well as 1280 px and 768 px. Produced by a script rather than by hand so they can be
    ...    regenerated after a UI change.
    [Tags]    screenshots
    FOR    ${width}    IN    1366    1280    768
        FOR    ${language}    IN    en    pl
            FOR    ${theme}    IN    light    dark
                Open The Application    /dev/components    ${width}    1000
                Select Options By    select[data-testid="language-select"]    value    ${language}
                ${current}=    Get Attribute    html    data-theme
                IF    "${current}" != "${theme}"
                    Click    button[data-testid="theme-toggle"]
                END
                Sleep    200ms
                Take Screenshot
                ...    ${SHOTS}/components-${theme}-${language}-${width}
                ...    fullPage=${True}
            END
        END
    END
    FOR    ${theme}    IN    light    dark
        Open The Application    /    1280    900
        ${current}=    Get Attribute    html    data-theme
        IF    "${current}" != "${theme}"
            Click    button[data-testid="theme-toggle"]
        END
        Sleep    200ms
        Take Screenshot    ${SHOTS}/overview-${theme}-en-1280
    END

The Activities Screen Says So When There Is Nothing To Show
    [Documentation]    This suite's application has no activities, which is the state a new
    ...    installation starts in. The screen must say what to do next rather than show an empty
    ...    table, and it must not show a count, a pager or an error.
    ...
    ...    The seeded counterpart of this screen is `ui_activities.robot`; the empty state cannot
    ...    be reached there, because the filter's options are built from the counts.
    [Tags]    smoke    states
    Open The Application    /activities
    Wait For Elements State    text="Nothing here yet"    visible
    Get Element States    text="Upload FIT files on the Data screen to see activities here."
    ...    contains    visible
    Get Element Count    table tbody tr    ==    0
    Get Element States    text="Could not load this"    contains    detached
    ${log}=    Get Console Log    full=${True}
    ${errors}=    Evaluate    [e.get("text", "") for e in $log if e.get("type") == "error"]
    Should Be Empty    ${errors}    msg=The empty Activities screen logged a console error

An Unknown Page Shows The Not Found State, Not A Blank Screen
    [Documentation]    The server returns the shell for any page path, so saying "not found" is
    ...    the client router's job.
    [Tags]    smoke    navigation
    Open The Application    /no-such-screen
    Get Element States    text="Could not load this"    contains    visible
