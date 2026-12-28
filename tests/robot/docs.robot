*** Settings ***
Documentation       Documentation is part of the definition of done, so it is tested.
...                 The user guide must exist in both languages with one structure, the
...                 generated files must match the code, and no link may dangle.
Library             Collections
Library             OgiDocs
Force Tags          docs


*** Test Cases ***
The User Guide Has The Same Files In Both Languages
    [Documentation]    A chapter that exists in one language and not the other is a chapter
    ...    half the users cannot read.
    [Tags]    smoke
    ${en}=    List Guide Files    en
    ${pl}=    List Guide Files    pl
    Should Not Be Empty    ${en}
    Lists Should Be Equal    ${en}    ${pl}    The two user guides hold different files

Every Guide Page Has The Same Heading Structure In Both Languages
    [Documentation]    Heading levels, not heading text: the words are translated, the
    ...    structure is not.
    [Tags]    smoke
    ${files}=    List Guide Files    en
    FOR    ${name}    IN    @{files}
        ${en}=    Get Guide Heading Shape    en    ${name}
        ${pl}=    Get Guide Heading Shape    pl    ${name}
        Should Not Be Empty    ${en}    ${name} has no headings at all
        Lists Should Be Equal    ${en}    ${pl}    ${name} differs in structure between en and pl
    END

Every Guide Page Has The Same Tables In Both Languages
    [Documentation]    A table dropped in translation loses the comparison it was making.
    ${files}=    List Guide Files    en
    FOR    ${name}    IN    @{files}
        ${en}=    Count Guide Tables    en    ${name}
        ${pl}=    Count Guide Tables    pl    ${name}
        Should Be Equal As Integers    ${en}    ${pl}    ${name} has a different number of tables
    END

No Document Links To A File That Does Not Exist
    [Documentation]    A dangling link in a guide written for a non-technical reader is a
    ...    dead end they cannot work around.
    [Tags]    smoke
    ${documents}=    List Markdown Documents
    Should Not Be Empty    ${documents}
    FOR    ${document}    IN    @{documents}
        ${broken}=    Find Broken Links    ${document}
        Should Be Empty    ${broken}    ${document} links to something missing: ${broken}
    END

The Generated Documentation Matches The Code
    [Documentation]    docs/dev/mcp-tools.md and the schema listing are generated. A commit
    ...    that changes the tools or the schema must regenerate them.
    [Tags]    smoke
    ${result}=    Check Generated Documentation
    Should Be Equal As Integers    ${result}[returncode]    0
    ...    Generated documentation is stale. Run: uv run python scripts/generate_docs.py${\n}${result}[stderr]

Every Endpoint The Application Serves Is In The Table
    [Documentation]    `docs/dev/api.md` opens with a table of every route, and a reader takes
    ...    it as complete. It was not: the whole nutrition family -- twenty-one routes, every one
    ...    of them in use -- was missing from it for as long as it existed, because nothing
    ...    compared the two. The OpenAPI document is generated from the code, so it is the side
    ...    that cannot be wrong.
    [Tags]    smoke
    ${wrong}=    Endpoints Missing From The Table
    Should Be Empty    ${wrong}
    ...    msg=the endpoint table in docs/dev/api.md disagrees with the application: ${wrong}

Every Guide Chapter Calls Its Screen What The Interface Calls It
    [Documentation]    A guide that tells the reader to open a menu item which is not there is
    ...    worse than one that says nothing. The Polish diary chapter said
    ...    "Żywienie" for six commits while the menu said "Dieta", and nobody
    ...    reading the English guide could have seen it.
    ...
    ...    The label comes from the interface's own `nav` block, so this cannot
    ...    drift: renaming a screen in `i18n` fails every chapter about it until
    ...    the words follow.
    [Tags]    docs
    FOR    ${language}    IN    en    pl
        ${wrong}=    Chapters That Name Their Screen Wrongly    ${language}
        Should Be Empty    ${wrong}
        ...    msg=the ${language} guide names a screen the interface does not have: ${wrong}
    END

The Documentation Site Builds With No Warning, And Holds Every Page
    [Documentation]    The site is built from these same files (ADR 0026), with warnings as
    ...    errors and none suppressed: a link to a page or an anchor that is not there fails
    ...    here. A Robot test rather than a CI job of its own, so it runs wherever the suite
    ...    runs, locally and in CI's backend jobs. Every page under docs/ but docs/ai/ is in it, so a chapter left out of
    ...    the navigation is noticed too. Skipped on Python 3.12 by version (ADR 0034), where the
    ...    docs group installs nothing: no Sphinx release there accepts a docutils without its two
    ...    advisories. On 3.13 and later a missing Sphinx fails here instead.
    [Tags]    docs-site
    ${python}=    The Python Version
    Skip If    $python < [3, 13]    the docs group installs on Python 3.13 and later only (ADR 0034)
    ${out}=    Set Variable    ${OUTPUT_DIR}${/}docs-site
    ${built}=    Build The Documentation Site    ${out}
    ${warnings}=    Catenate    SEPARATOR=\n    @{built}[warnings]
    Should Be Equal As Integers    ${built}[returncode]    0
    ...    msg=the documentation site does not build cleanly:\n${warnings}
    Should Be Empty    ${built}[warnings]    msg=${warnings}
    ${expected}=    Pages The Site Should Have
    FOR    ${page}    IN    @{expected}
        List Should Contain Value    ${built}[pages]    ${page}    msg=the site has no ${page}
    END

A Link That Leaves The Site Goes To The Repository, But Only To A File That Exists
    [Documentation]    docs/ai/ is not part of the site, and the README is not under docs/,
    ...    so the site points such links at the repository. A target that does not exist is
    ...    left alone, so the build above reports it instead of linking to nothing.
    [Tags]    docs-site
    ${into_ai}=    Where The Site Sends A Link    dev/testing.md    ../ai/PITFALLS.md#a-heading
    Should Be Equal    ${into_ai}
    ...    https://github.com/FPGArtktic/open-garmin-insights/blob/main/docs/ai/PITFALLS.md#a-heading
    ${readme}=    Where The Site Sends A Link    index.md    ../README.md
    Should Be Equal    ${readme}    https://github.com/FPGArtktic/open-garmin-insights/blob/main/README.md
    ${folder}=    Where The Site Sends A Link    index.md    adr/
    Should Be Equal    ${folder}    https://github.com/FPGArtktic/open-garmin-insights/tree/main/docs/adr
    ${missing}=    Where The Site Sends A Link    dev/testing.md    ../ai/NO-SUCH-FILE.md
    Should Be Equal    ${missing}    ../ai/NO-SUCH-FILE.md
    ${page}=    Where The Site Sends A Link    dev/testing.md    api.md#recipes
    Should Be Equal    ${page}    api.md#recipes
