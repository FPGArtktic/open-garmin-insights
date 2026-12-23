*** Settings ***
Documentation       The user guide on the Help screen, clicked through in a real browser.
...
...                 The guide is bundled so that it opens with no network and describes the
...                 installed version. What is checked here is the part a person would notice:
...
...                 **Every chapter renders, in both languages.** The Markdown renderer is the
...                 project's own and covers a stated subset, so each chapter is opened and its
...                 text searched for markup left over -- `**`, `](`, a fence, a heading marker --
...                 and every picture it shows must have loaded. A construct the renderer does
...                 not know shows up here as a failure naming the chapter.
...
...                 **The guide's own links work inside the application**: a chapter link opens
...                 the chapter, a link to a heading in another chapter lands on that heading,
...                 and the contents are one click back.
...
...                 **A chapter that is not there says so**, and the file it would have been is a
...                 404 rather than the application's own page.
...
...                 Needs a browser: `uv run rfbrowser init` once per machine. Tagged `ui`.

Library             Browser    timeout=20s
Library             OgiProcess
Library             OperatingSystem
Library             String

Resource            interface.resource

Force Tags          ui    help

Suite Setup         Start The Served Application
Suite Teardown      Run Keywords    Close Browser    ALL    AND    Stop The Application Process
Test Setup          The Application Is In English And Metric


*** Variables ***
${SHOTS}            ${CURDIR}/../../build/robot/screenshots
${GUIDE}            ${CURDIR}/../../docs/user


*** Test Cases ***
The Menu Opens The Contents, And A Chapter Opens From Them
    [Tags]    smoke
    New Page    ${BASE}/
    Click    [data-testid="main-nav"] a[href="/help"]
    Wait For Elements State    [data-testid="help-chapter"] h2    visible
    ${title}=    Get Text    [data-testid="help-chapter"] h2 >> nth=0
    Should Contain    ${title}    user guide
    ${chapters}=    Get Element Count    [data-testid="help-chapter"] a[href^="/help/"]
    Should Be True    ${chapters} >= 16    msg=the contents link to only ${chapters} chapters
    Click    [data-testid="help-chapter"] a[href="/help/first-start"]
    Wait For Elements State    [data-testid="help-chapter"] h2 >> text=Starting it for the first time
    ...    visible
    ${url}=    Get Url
    Should End With    ${url}    /help/first-start
    Get Element Count    [data-testid="help-chapter"] h3 >> text=Stopping the application
    ...    ==    1
    Click    [data-testid="help-contents"]
    Wait For Elements State    [data-testid="help-chapter"] a[href="/help/first-start"]    visible
    ${url}=    Get Url
    Should End With    ${url}    /help

A Link To A Heading In Another Chapter Lands On That Heading
    [Documentation]    The assistant chapter points at one section of the privacy chapter. The
    ...    chapter opens, and the heading it names is the one that has focus: a keyboard or
    ...    screen-reader user is taken to it as much as a reader with a mouse.
    New Page    ${BASE}/help/assistant
    Wait For Elements State    [data-testid="help-chapter"] h2    visible
    Click    [data-testid="help-chapter"] a[href="/help/privacy#the-assistant"]
    Wait For Elements State    [data-testid="help-chapter"] h2 >> text=Your privacy    visible
    ${url}=    Get Url
    Should End With    ${url}    /help/privacy#the-assistant
    Wait For Condition    Element States    id=the-assistant    contains    focused
    ...    message=the heading the link named did not receive focus

Every Chapter Renders With No Markup Left And Every Picture Loaded
    [Documentation]    Both languages, every file in `docs/user`. The renderer handles a
    ...    stated subset of Markdown; this is what proves the subset is the guide's.
    [Tags]    slow
    FOR    ${language}    IN    en    pl
        Put The Settings    ${BASE}    language=${language}
        New Context
        ${files}=    List Files In Directory    ${GUIDE}/${language}    pattern=*.md
        FOR    ${file}    IN    @{files}
            ${chapter}=    Fetch From Left    ${file}    .md
            ${path}=    Set Variable If    '${chapter}' == 'index'    /help    /help/${chapter}
            New Page    ${BASE}${path}
            Wait For Elements State    [data-testid="help-chapter"] h2    visible
            ${text}=    Get Text    [data-testid="help-chapter"]
            Should Not Contain    ${text}    **    msg=${language}/${file}: bold markup was left in the text
            Should Not Contain    ${text}    ](    msg=${language}/${file}: a link was left as Markdown
            Should Not Contain    ${text}    \`\`\`    msg=${language}/${file}: a code fence was left in the text
            Should Not Match Regexp    ${text}    (?m)^#{1,6}\\s
            ...    msg=${language}/${file}: a heading marker was left in the text
            Should Not Match Regexp    ${text}    (?m)^\\s*(-|\\d+\\.)\\s
            ...    msg=${language}/${file}: a list item was left as text
            # Fetched rather than waited for: the pictures are `loading="lazy"`, and one below the
            # fold never loads in a page nobody scrolls, so waiting on it hung the first version.
            ${broken}=    Evaluate JavaScript    ${None}
            ...    async () => {
            ...    const sources = [...document.querySelectorAll('[data-testid="help-chapter"] img')].map((image) => image.getAttribute('src'));
            ...    const checks = await Promise.all(sources.map(async (src) => { const answer = await fetch(src); return answer.ok && (answer.headers.get('content-type') || '').startsWith('image/') ? null : src; }));
            ...    return checks.filter(Boolean);
            ...    }
            Should Be Empty    ${broken}    msg=${language}/${file}: pictures that did not load: ${broken}
            Close Page
        END
        Close Context
    END

The Guide Follows The Interface Language
    Put The Settings    ${BASE}    language=pl
    New Page    ${BASE}/help
    Wait For Elements State    [data-testid="help-chapter"] h2    visible
    ${title}=    Get Text    [data-testid="help-chapter"] h2 >> nth=0
    Should Contain    ${title}    podręcznik użytkownika
    ${back}=    Get Element Count    [data-testid="help-contents"]
    Should Be Equal As Integers    ${back}    0    msg=the contents link back to themselves

A Chapter That Is Not There Says So, And Its File Is A 404
    [Documentation]    The application answers every unknown path with its own page, so a
    ...    client route can be opened directly. A guide file is not a route: without the
    ...    exception the missing chapter arrived as the application's page source with a 200.
    New Page    ${BASE}/help/no-such-chapter
    Wait For Elements State    [data-testid="help"] >> text=not in the guide    visible
    ${status}=    Evaluate JavaScript    ${None}
    ...    async () => (await fetch('/guide/en/no-such-chapter.md')).status
    Should Be Equal As Integers    ${status}    404
    ${page}=    Evaluate JavaScript    ${None}
    ...    async () => (await fetch('/help/no-such-chapter')).status
    Should Be Equal As Integers    ${page}    200    msg=the help route itself no longer opens directly

The Help Screen In Both Themes, Both Languages And Three Widths
    [Documentation]    A chapter with pictures, a list and a quote. 1366x768 is the laptop this
    ...    is aimed at; 768 is the narrow layout, where a picture or a table must not push the
    ...    page sideways.
    [Tags]    screenshot
    Create Directory    ${SHOTS}
    FOR    ${language}    IN    en    pl
        Put The Settings    ${BASE}    language=${language}
        FOR    ${width}    ${height}    IN    1366    1000    768    1000    1366    768
            New Context    viewport={'width': ${width}, 'height': ${height}}
            New Page    ${BASE}/help/charts
            Wait For Elements State    [data-testid="help-chapter"] img    visible
            Take Screenshot    ${SHOTS}/help-light-${language}-${width}x${height}    fullPage=${True}
            Click    button[data-testid="theme-toggle"]
            Take Screenshot    ${SHOTS}/help-dark-${language}-${width}x${height}    fullPage=${True}
            ${overflow}=    Evaluate JavaScript    ${None}
            ...    () => document.documentElement.scrollWidth - document.documentElement.clientWidth
            Should Be Equal As Integers    ${overflow}    0
            ...    msg=the help screen scrolls sideways at ${width} px in ${language}
            Close Context
        END
    END


*** Keywords ***
Start The Served Application
    ${dir}=    Join Path    ${TEMPDIR}    ogi-ui-help
    Remove Directory    ${dir}    recursive=${True}
    Start The Application As A Process    ${dir}
    ${url}=    Get Base Url
    Set Suite Variable    ${BASE}    ${url}
    New Browser    ${BROWSER}    headless=${True}
