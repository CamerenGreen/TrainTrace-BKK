# Release source

Production source is https://github.com/CamerenGreen/TrainTrace-BKK, branch `main`.
Run `pwsh -File scripts/release.ps1 -Profile aws-projects` from a local unsynced checkout.
The script refuses dirty trees, other branches, other origin URLs, or commits that do not match GitHub main.
It tests and builds the frontend, exports data from the same routing code, tests the parser, and deploys the complete AWS stack.
The frontend publishes a `release.json` containing its commit. Raw S3 uploads carry the same commit in `source-revision` metadata.
The AWS stack owns the parser, S3 data and frontend buckets, Glue catalog, Athena workgroup, CloudFront and parser failure queue.
Vercel automatic Git deployment is disabled in `vercel.json`. Old Vercel deployments may remain accessible; they are not the canonical site. Manual Vercel redeployments must not be used.
There is no second CI deployment workflow. A Git push alone does not deploy; the release command deploys the verified main commit.
For rollback, revert changes on main, push the revert, and run the same release command. Do not release from a separate old checkout.
Do not sync OneDrive copies or upload `dist` manually. Keep AWS credentials in the user profile, never in Git or frontend code.
After release verify `/release.json`, the home page and JS/CSS assets, and query Athena for the expected route count.
A failed release can leave CloudFormation or uploads partially updated. Resolve the failure, then rerun the same source commit; do not publish from another branch.
