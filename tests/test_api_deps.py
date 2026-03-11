from unittest.mock import MagicMock, patch

from sqlalchemy.orm import Session

from src.api.deps import get_db_session


def test_get_db_session_yields_valid_session() -> None:
    gen = get_db_session()
    session = next(gen)
    assert isinstance(session, Session)
    # Exhaust the generator to trigger cleanup
    try:
        gen.send(None)
    except StopIteration:
        pass


def test_get_db_session_calls_close_on_exit() -> None:
    """Verify that session.close() is called when the generator exits."""
    mock_session = MagicMock(spec=Session)
    mock_factory = MagicMock(return_value=mock_session)

    with patch("src.api.deps._get_session_factory", return_value=mock_factory):
        gen = get_db_session()
        session = next(gen)
        assert session is mock_session
        gen.close()

    mock_session.close.assert_called_once()
