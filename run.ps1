# Windows replacement for the playbook's Makefile.
#   .\run.ps1 parse        # full BGL parse (run in its own terminal)
#   .\run.ps1 sample       # parse the 2k fixture into data/sample
#   .\run.ps1 day1         # every Day 1 step in order
#   .\run.ps1 judge        # retrain the ML trouble judge, then .\run.ps1 detect
#   .\run.ps1 app | test
param([Parameter(Mandatory = $true)][string]$Step, [string[]]$Rest)

$py = { param($mod) uv run python -m $mod @Rest; if ($LASTEXITCODE) { exit $LASTEXITCODE } }

switch ($Step) {
    'sample'   { uv run python -m logpulse.parse.run --path tests/fixtures/BGL_2k.log --out data/sample }
    'parse'    { & $py 'logpulse.parse.run' }
    'metrics'  { & $py 'logpulse.metrics.windows' }
    'judge'    { & $py 'logpulse.detect.judge' }      # retrain the ML trouble judge (models/judge.txt)
    'detect'   { & $py 'logpulse.detect.run' }
    'agent'    { uv run python -m logpulse.agents.log_analyst --top 10 }
    'eval'     { & $py 'logpulse.eval.validate' }
    'summary'  { & $py 'logpulse.agents.summary' }
    'fixtures' { & $py 'logpulse.fixtures' }
    'day1'     { foreach ($s in 'parse','metrics','judge','detect','agent','eval','summary') { & $PSCommandPath $s } }
    'app'      { uv run streamlit run app/Home.py }
    'test'     { uv run pytest -q }
    default    { Write-Error "unknown step: $Step" }
}
