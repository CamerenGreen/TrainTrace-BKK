param([string]$Profile = 'aws-projects')
$ErrorActionPreference = 'Stop'
Set-Location (Split-Path $PSScriptRoot -Parent)
. "$PSScriptRoot/release-source.ps1"
$revision = Assert-ReleaseSource
$region = 'us-east-2'
$stack = 'traintrace-data'
$awsCommand = Get-Command aws -ErrorAction SilentlyContinue
$aws = if ($awsCommand) { $awsCommand.Source } else { Join-Path $env:LOCALAPPDATA 'Programs\Amazon\AWSCLIV2\aws.exe' }
function Run-Native {
    param([string]$Program, [string[]]$Arguments)
    & $Program @Arguments
    if ($LASTEXITCODE -ne 0) { throw "$Program failed with exit code $LASTEXITCODE" }
}
Run-Native $aws @('sts','get-caller-identity','--profile',$Profile,'--region',$region)
Run-Native 'npm' @('ci')
Run-Native 'npm' @('test')
Run-Native 'npm' @('run','build')
Run-Native 'npm' @('run','export:od')
Run-Native 'npm' @('run','test:parser')
$env:SAM_CLI_TELEMETRY = '0'
Run-Native 'uvx' @('--from','aws-sam-cli','sam','validate','--lint','--template-file','aws/template.yaml','--region',$region)
Run-Native 'uvx' @('--from','aws-sam-cli','sam','build','--template-file','aws/template.yaml')
Run-Native 'uvx' @('--from','aws-sam-cli','sam','deploy','--template-file','.aws-sam/build/template.yaml','--stack-name',$stack,'--region',$region,'--profile',$Profile,'--resolve-image-repos','--resolve-s3','--capabilities','CAPABILITY_IAM','--no-confirm-changeset','--no-fail-on-empty-changeset')
$outputJson = & $aws cloudformation describe-stacks --stack-name $stack --region $region --profile $Profile --query 'Stacks[0].Outputs'
if ($LASTEXITCODE -ne 0) { throw 'Cannot read deployment outputs.' }
$outputs = @{}
($outputJson | ConvertFrom-Json) | ForEach-Object { $outputs[$_.OutputKey] = $_.OutputValue }
if (!(Test-Path 'dist/index.html') -or !$outputs.WebsiteBucketName -or !$outputs.RawBucketName) { throw 'Missing release artifacts or outputs.' }
$manifest = @{revision=$revision;repository='https://github.com/CamerenGreen/TrainTrace-BKK';deployedAt=[DateTime]::UtcNow.ToString('o')}
$manifest | ConvertTo-Json | Set-Content dist/release.json
# Publish content-addressed assets before the entry point; retain previous assets for open tabs.
Run-Native $aws @('s3','sync','dist/',"s3://$($outputs.WebsiteBucketName)/",'--exclude','index.html','--exclude','release.json','--cache-control','public,max-age=31536000,immutable','--region',$region,'--profile',$Profile,'--no-progress')
foreach ($file in @('index.html','release.json')) {
    Run-Native $aws @('s3','cp',"dist/$file","s3://$($outputs.WebsiteBucketName)/$file",'--cache-control','no-cache','--region',$region,'--profile',$Profile,'--no-progress')
}
Run-Native $aws @('s3','cp','data-export/od-matrix.json',"s3://$($outputs.RawBucketName)/raw/od-matrix.json",'--metadata',"source-revision=$revision",'--region',$region,'--profile',$Profile,'--no-progress')
Run-Native $aws @('cloudfront','create-invalidation','--distribution-id',$outputs.WebsiteDistributionId,'--paths','/index.html','/','/release.json','--profile',$Profile)
Write-Output "Released $revision to $($outputs.WebsiteUrl)"
