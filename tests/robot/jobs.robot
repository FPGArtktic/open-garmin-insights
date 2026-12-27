*** Settings ***
Documentation     The job board: work that outlives a request, in a thread of its own.
...
...               The board is exercised through every endpoint that starts a job; this suite
...               holds the one property those tests could only hit by chance. A job is listed
...               only once its thread is running. Listed first and started afterwards, a test that
...               waited for it found a thread "not started" -- on a Windows machine slow enough to
...               open the gap -- and a shutdown in the same gap found the worker not alive, did
...               not wait for it, and closed the database while it was about to write.
Library           OgiJobs
Force Tags        jobs

*** Test Cases ***
A Job Is Listed Only After Its Thread Has Started
    [Tags]    smoke
    ${seen}=    Start A Job And Watch When It Is Listed
    Should Be Equal    ${seen}[listed_before_start]    ${False}
    Should Be Equal    ${seen}[listed_thread_alive]    ${True}
    Should Be Equal    ${seen}[state]    finished
