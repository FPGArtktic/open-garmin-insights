*** Settings ***
Documentation       Shared setup for the interface suites.
...
...                 One application serves a whole suite, so a setting one test stores is still
...                 stored for the next one. Everything here is about putting that right.

Library             OgiInterface


*** Variables ***
# The browser every interface suite opens. Chromium is what the suites are written and
# checked against; `--variable BROWSER:firefox` runs them in Firefox instead, once
# `uv run rfbrowser install firefox` has fetched it.
${BROWSER}          chromium


*** Keywords ***
The Application Is In English And Metric
    [Documentation]    Put the two settings a screenshot moves back where every suite expects
    ...    them, before each test rather than after it: a test that fails halfway through would
    ...    otherwise leave the application in Polish for everything after it.
    ...
    ...    These two reach the server now, which is what the Settings screen is for. Before it,
    ...    they lived in `localStorage` and nowhere else, and a fresh browser context -- which
    ...    every test opens -- had none, so nothing leaked and nothing needed resetting.
    ...
    ...    That the **default** is metric, on an English interface as much as a Polish one, is a
    ...    different claim and is asserted on a fresh application in `api.robot`. This keyword
    ...    only makes a suite independent of the test before it, and of the locale of the machine
    ...    it runs on.
    ${response}=    Put The Settings    ${BASE}    language=en    units=metric
    Should Be Equal As Integers    ${response}[status]    200
    ...    msg=the suite could not put the application back into English and metric; the server said: ${response}[said]
