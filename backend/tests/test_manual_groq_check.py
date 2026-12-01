import pytest
from app.ai.manual_groq_check import main
from app.ai.groq import GroqProvider, GroqProviderError
from app.config import Settings


@pytest.mark.parametrize('code', ['authentication', 'rate_limit', 'model_or_request_unavailable', 'timeout'])
def test_manual_check_reports_safe_code_without_key(monkeypatch, capsys, code):
    import app.ai.manual_groq_check as check
    monkeypatch.setattr(check, 'get_settings', lambda: Settings(groq_api_key='private-key-do-not-print'))
    monkeypatch.setattr('sys.argv', ['manual_groq_check', '--live'])
    async def fail(*args, **kwargs):
        raise GroqProviderError(code)
    monkeypatch.setattr(GroqProvider, 'analyze_resume', fail)
    assert main() == 1
    output = capsys.readouterr().out
    assert code in output and 'private-key-do-not-print' not in output
    assert '"roast_produced": false' in output


def test_manual_check_requires_explicit_live_flag(monkeypatch):
    monkeypatch.setattr('sys.argv', ['manual_groq_check'])
    with pytest.raises(SystemExit):
        main()
