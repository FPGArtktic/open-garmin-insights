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
