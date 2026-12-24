*** Settings ***
Documentation       Map tiles for the route map: one tile at a time, through `http.py`, kept on disk.
...
...                 The route map is the second feature that contacts a server outside this
...                 computer, and the tile server's usage policy says more about what must not be
...                 sent than about what must: no tile nobody is looking at, no Referer, no
...                 `no-cache`, a stable User-Agent, the caching headers honoured, and a refusal
...                 backed off from (policy read 2026-12-24, ADR 0007). Each of those has a test
...                 here, on the real endpoint and the real client, over a scripted tile server
...                 that records every request it is sent.

Library             OgiTiles
Library             OgiHttp

Test Teardown       Close Everything

Force Tags          tiles    route


*** Test Cases ***
A Tile Is Fetched Once And Then Served From The Disk
    [Documentation]    The whole feature: the first request reaches the tile server and keeps
    ...    the tile, the second is answered from the disk and the tile server hears nothing.
    [Tags]    smoke
    Open The Application
    ${first}=    Ask For A Tile    14    9000    5400
    Should Be Equal As Integers    ${first}[status]    200
    Should Be Equal    ${first}[content_type]    image/png
    Should Be Equal    ${first}[cache]    miss
    ${tile}=    The Tile Of Shade    200
    Should Be Equal    ${first}[body]    ${tile}
    ${second}=    Ask For A Tile    14    9000    5400
    Should Be Equal As Integers    ${second}[status]    200
    Should Be Equal    ${second}[cache]    hit
    Should Be Equal    ${second}[body]    ${tile}
    ${requests}=    Requests Received
    Length Should Be    ${requests}    1
    Should End With    ${requests}[0][url]    /14/9000/5400.png
    ${kept}=    Tiles Kept On Disk
    Should Be Equal    ${kept}    ${{ ['14/9000/5400.png'] }}

Only The Tile Asked For Is Fetched
    [Documentation]    No neighbour, no other zoom level: the policy forbids prefetching, so
    ...    one request out for one request in, and nothing on disk but that tile.
    Open The Application
    Ask For A Tile    10    500    300
    ${requests}=    Requests Received
    Length Should Be    ${requests}    1
    ${kept}=    Tiles Kept On Disk
    Length Should Be    ${kept}    1

The Request Says Who Is Asking And Nothing Else
    [Documentation]    The application's own User-Agent, no Referer and nothing that tells the
    ...    tile server to skip its cache.
    Open The Application
    Ask For A Tile    12    2200    1300
    ${requests}=    Requests Received
    ${request}=    Set Variable    ${requests}[0]
    ${expected}=    Get User Agent
    Should Be Equal    ${request}[user_agent]    ${expected}
    Should Be Equal    ${request}[referer]    ${None}
    Should Be Equal    ${request}[cache_control]    ${None}
    Should Be Equal    ${request}[pragma]    ${None}

A Tile That Does Not Exist Is Refused Without Asking
    [Documentation]    Zoom 20, a column past the edge of the world, a negative row: each is
    ...    refused here, and the tile server is not troubled with it.
    Open The Application
    FOR    ${z}    ${x}    ${y}    IN    20    0    0    3    8    0    3    0    8    3    0    -1
        ${answer}=    Ask For A Tile    ${z}    ${x}    ${y}
        Should Be Equal As Integers    ${answer}[status]    404    ${z}/${x}/${y} was not refused
        Should Be Equal    ${answer}[detail]    tile_out_of_range
    END
    ${requests}=    Requests Received
    Length Should Be    ${requests}    0

Offline, A Tile Not On Disk Is Refused And Nothing Is Asked
    [Documentation]    Offline mode means no outbound connection, and a map tile is one.
    Open The Application    offline=${True}
    ${answer}=    Ask For A Tile    14    9000    5400
    Should Be Equal As Integers    ${answer}[status]    409
    Should Be Equal    ${answer}[detail]    tiles_offline
    ${requests}=    Requests Received
    Length Should Be    ${requests}    0

Offline, A Tile Already On Disk Is Still Served
    [Documentation]    Kept from an earlier online session, a tile is a file on this computer,
    ...    and reading a file is not a connection. Even one long past its freshness.
    ${first}=    Get A Tile At    14    9000    5400
    Should Be Equal    ${first}[cached]    ${False}
    Forget The Requests
    ${later}=    Get A Tile At    14    9000    5400    seconds_from_now=${{ 365 * 24 * 3600 }}
    ...    offline=${True}
    Should Be Equal    ${later}[cached]    ${True}
    Should Be Equal    ${later}[body]    ${first}[body]
    ${requests}=    Requests Received
    Length Should Be    ${requests}    0

Offline, Nothing Is Asked Even With The Disk Empty
    ${answer}=    Get A Tile At    14    9000    5400    offline=${True}
    Should Be Equal    ${answer}[code]    tiles_offline
    ${requests}=    Requests Received
    Length Should Be    ${requests}    0

A Tile Is Kept As Long As Its Answer Allows
    [Documentation]    `max-age=60`: asked again at 30 s, served from the disk; at 90 s, asked
    ...    of the tile server again.
    The Tile Server Answers    cache_control=max-age=60
    Get A Tile At    14    9000    5400
    ${fresh}=    Get A Tile At    14    9000    5400    seconds_from_now=30
    Should Be Equal    ${fresh}[cached]    ${True}
    ${requests}=    Requests Received
    Length Should Be    ${requests}    1
    Get A Tile At    14    9000    5400    seconds_from_now=90
    ${requests}=    Requests Received
    Length Should Be    ${requests}    2

An Answer With No Caching Headers Is Kept For Seven Days
    [Documentation]    The policy's minimum when the headers cannot be honoured.
    ${week}=    Default Freshness Seconds
    Should Be Equal As Integers    ${week}    604800
    Get A Tile At    14    9000    5400
    Get A Tile At    14    9000    5400    seconds_from_now=${{ ${week} - 60 }}
    ${requests}=    Requests Received
    Length Should Be    ${requests}    1
    Get A Tile At    14    9000    5400    seconds_from_now=${{ ${week} + 60 }}
    ${requests}=    Requests Received
    Length Should Be    ${requests}    2

An Expired Tile Is Asked For Conditionally And A 304 Keeps It
    [Documentation]    The stale tile's ETag and date go with the request, the tile server says
    ...    nothing changed, and the tile on disk is kept and served, fresh again.
    The Tile Server Answers    shade=120    cache_control=max-age=60    etag="abc"
    ...    last_modified=Wed, 23 Dec 2026 10:00:00 GMT
    ${first}=    Get A Tile At    14    9000    5400
    The Tile Server Answers    status=304    cache_control=max-age=60
    ${again}=    Get A Tile At    14    9000    5400    seconds_from_now=120
    Should Be Equal    ${again}[cached]    ${True}
    Should Be Equal    ${again}[body]    ${first}[body]
    ${requests}=    Requests Received
    Should Be Equal    ${requests}[1][if_none_match]    "abc"
    Should Be Equal    ${requests}[1][if_modified_since]    Wed, 23 Dec 2026 10:00:00 GMT
    # Fresh again for another minute: no third request at 150 s.
    Get A Tile At    14    9000    5400    seconds_from_now=150
    ${requests}=    Requests Received
    Length Should Be    ${requests}    2

A Changed Tile Replaces The Old One
    The Tile Server Answers    shade=120    cache_control=max-age=60
    Get A Tile At    14    9000    5400
    The Tile Server Answers    shade=40    cache_control=max-age=60
    ${new}=    Get A Tile At    14    9000    5400    seconds_from_now=120
    ${expected}=    The Tile Of Shade    40
    Should Be Equal    ${new}[body]    ${expected}
    Should Be Equal    ${new}[cached]    ${False}

A Tile Server That Fails Leaves The Old Tile In Place
    [Documentation]    An old map under the track is better than a hole in it.
    The Tile Server Answers    cache_control=max-age=60
    ${first}=    Get A Tile At    14    9000    5400
    The Tile Server Does Not Answer
    ${stale}=    Get A Tile At    14    9000    5400    seconds_from_now=120
    Should Be Equal    ${stale}[cached]    ${True}
    Should Be Equal    ${stale}[body]    ${first}[body]

A Tile Server That Fails With Nothing On Disk Is Reported
    Open The Application
    The Tile Server Does Not Answer
    ${answer}=    Ask For A Tile    14    9000    5400
    Should Be Equal As Integers    ${answer}[status]    502
    Should Be Equal    ${answer}[detail]    tiles_unreachable
    ${kept}=    Tiles Kept On Disk
    Should Be Empty    ${kept}

What Is Not A Tile Is Neither Kept Nor Shown
    [Documentation]    An error page served with 200, or a 404: nothing is written to the
    ...    cache, so the next request asks again rather than serving the page as a map.
    Open The Application
    The Tile Server Answers    body=<html>Service unavailable</html>
    ${answer}=    Ask For A Tile    14    9000    5400
    Should Be Equal As Integers    ${answer}[status]    502
    The Tile Server Answers    status=404    body=not found
    ${answer}=    Ask For A Tile    14    9000    5400
    Should Be Equal As Integers    ${answer}[status]    502
    ${kept}=    Tiles Kept On Disk
    Should Be Empty    ${kept}
    ${left}=    Temporary Files Left In The Cache
    Should Be Empty    ${left}

A Refusal Stops Every Fetch For A While
    [Documentation]    A 429 or a 403 means the tile server wants less from this address, so
    ...    nothing is asked of it until the back-off has passed -- not this tile, not another.
    FOR    ${status}    IN    429    403
        Close Everything
        The Tile Server Answers    status=${status}    body=slow down
        ${refused}=    Get A Tile At    14    9000    5400
        Should Be Equal    ${refused}[code]    tiles_unreachable
        The Tile Server Answers
        ${other}=    Get A Tile At    14    9001    5400    seconds_from_now=60
        Should Be Equal    ${other}[code]    tiles_unreachable
        ${requests}=    Requests Received
        Length Should Be    ${requests}    1    a tile was asked for during the back-off after ${status}
        ${wait}=    Back Off Seconds
        ${after}=    Get A Tile At    14    9001    5400    seconds_from_now=${{ ${wait} + 1 }}
        Should Be Equal    ${after}[code]    ${None}
        ${requests}=    Requests Received
        Length Should Be    ${requests}    2
        Forget The Requests
    END
