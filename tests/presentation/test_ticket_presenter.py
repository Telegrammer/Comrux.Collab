import jwt

from presentation.presenters.ticket import TicketPresenter


def test_ticket_presenter_decodes_base_claims() -> None:
    token = jwt.encode(
        payload={
            "jti": "ticket-1",
            "sub": "user-1",
            "usr": "Alice",
            "ref": "doc-1",
            "grp": "group-1",
            "exp": 1893456000.0,
        },
        key="secret",
        algorithm="HS256",
    )
    presenter = TicketPresenter(public_key="secret", algorithm="HS256")

    ticket = presenter.present(token)

    assert ticket.id == "ticket-1"
    assert ticket.user_id == "user-1"
    assert ticket.user_name == "Alice"
    assert ticket.document_id == "doc-1"
    assert ticket.group_id == "group-1"
    assert ticket.team_id is None
    assert ticket.team_name is None
    assert ticket.team_color is None


def test_ticket_presenter_decodes_optional_team_claims() -> None:
    token = jwt.encode(
        payload={
            "jti": "ticket-2",
            "sub": "user-2",
            "usr": "Bob",
            "ref": "doc-2",
            "grp": "group-2",
            "exp": 1893456000.0,
            "tid": "team-2",
            "tnm": "BlueTeam",
            "tcl": "#223344",
        },
        key="secret",
        algorithm="HS256",
    )
    presenter = TicketPresenter(public_key="secret", algorithm="HS256")

    ticket = presenter.present(token)

    assert ticket.team_id == "team-2"
    assert ticket.team_name == "BlueTeam"
    assert ticket.team_color == "#223344"
