function Assert-ReleaseSource {
    $branch = git branch --show-current
    if ($LASTEXITCODE -ne 0 -or $branch -ne 'main') { throw 'Release only from main.' }
    if (git status --porcelain) { throw 'Commit all changes before release.' }
    $remote = git remote get-url origin
    if ($remote -ne 'https://github.com/CamerenGreen/TrainTrace-BKK.git') { throw 'Unexpected deployment source repository.' }
    git fetch origin main
    if ($LASTEXITCODE -ne 0) { throw 'Cannot verify GitHub main.' }
    $revision = git rev-parse HEAD
    $published = git rev-parse origin/main
    if ($revision -ne $published) { throw 'Local main must exactly match GitHub main.' }
    return $revision
}
