from scam_check.billing import Ledger


def test_free_then_pay(monkeypatch):
    monkeypatch.setenv("SCAM_CHECK_FREE", "2")
    led = Ledger()
    for _ in range(2):
        led.used("agentA")
    assert led.left("agentA") == 0 and led.left("agentB") == 2
    ref, funds, _ = led.offer("agentA")
    ok, why = led.accept("agentA", ref, "ABC", funds, "wallet", verify=lambda *a: True)
    assert ok and led.left("agentA") == 100
    again = led.accept("agentA", ref, "abc", funds, "wallet", verify=lambda *a: True)
    assert not again[0]


def test_payment_must_be_on_the_ledger(monkeypatch):
    led = Ledger()
    ref, funds, _ = led.offer("agentA")
    assert led.accept("agentA", ref, "tx1", funds, "wallet", verify=lambda *a: False) == \
        (False, "payment could not be verified")
    assert not led.accept("agentA", ref, "tx2", {**funds, "amount": "0.1"}, "wallet", verify=lambda *a: True)[0]
    assert not led.accept("agentB", ref, "tx3", funds, "wallet", verify=lambda *a: True)[0]



def test_memory_messages_match_agent_memory():
    # Agent Memory answers only messages whose schema digest equals its own (docstrings count); first 16 hex digits
    from uagents import Model
    from scam_check.protocol import Learn, MemoryReply, Recall
    want = {Learn: "d09c70dc7f49ac63", Recall: "c91c32f4da904881", MemoryReply: "0f670ddf89b884f3"}
    for m, d in want.items():
        assert Model.build_schema_digest(m).split(":")[1].startswith(d), m.__name__
