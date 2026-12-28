import asyncio
import re
from pathlib import Path

import pytest

from walk.browser import Missed, open_shop, ref

SHOP = Path("shop")


async def test_a_page_is_a_list_of_things_with_numbers(tmp_path):
    async with open_shop(SHOP, tmp_path) as visit:
        assert re.search(r'button "Join the club" \[ref=e\d+\]', await visit.look())


async def test_a_click_is_written_down_with_proof(tmp_path):
    async with open_shop(SHOP, tmp_path) as visit:
        await visit.click(ref(await visit.look(), "Join the club"))
        step = visit.steps[0]
        assert (step.number, step.action, step.words) == (1, "click", "Join the club")
        assert step.address == "http://shop.test/?shop=01"
        assert (tmp_path / step.before).read_bytes() != (tmp_path / step.after).read_bytes()


async def test_our_count_is_the_same_as_the_shops_own_count(tmp_path):
    async with open_shop(SHOP, tmp_path) as visit:
        for words in ("My account", "My orders", "Basket"):
            await visit.click(ref(await visit.look(), words))
        assert visit.clicks == 3
        assert await visit.stored("clicks") == "3"


async def test_a_click_that_hits_nothing_does_not_count(tmp_path):
    async with open_shop(SHOP, tmp_path) as visit:
        await visit.look()
        with pytest.raises(Missed):
            await visit.click("e999")
        with pytest.raises(Missed):
            await visit.click("e1 >> visible=true")
        assert visit.clicks == 0


async def test_going_back_is_a_step_but_not_a_click(tmp_path):
    async with open_shop(SHOP, tmp_path) as visit:
        await visit.click(ref(await visit.look(), "My account"))
        await visit.back()
        assert "Blue mug" in await visit.look()
        assert [s.action for s in visit.steps] == ["click", "back"]
        assert visit.clicks == 1


async def test_a_new_visitor_starts_empty(tmp_path):
    for _ in range(2):
        async with open_shop(SHOP, tmp_path) as visit:
            assert await visit.stored("clicks") is None
            await visit.click(ref(await visit.look(), "My account"))


async def test_the_browser_cannot_leave_the_shop(tmp_path):
    knocks = []

    async def somebody_else(reader, writer):
        knocks.append(await reader.readline())
        writer.close()

    server = await asyncio.start_server(somebody_else, "127.0.0.1", 0)
    outside = f"127.0.0.1:{server.sockets[0].getsockname()[1]}"
    evil = tmp_path / "evil"
    evil.mkdir()
    (evil / "index.html").write_text(f"""<a href="http://{outside}/link">Prize</a>
        <button onclick="window.open('http://{outside}/window')">Window</button>
        <img src="http://{outside}/picture"><iframe src="http://{outside}/frame"></iframe>
        <script>fetch('http://{outside}/fetch', {{mode: 'no-cors'}}).catch(() => 0)
        navigator.sendBeacon('http://{outside}/beacon'); new WebSocket('ws://{outside}/socket')</script>""")
    async with server, open_shop(evil, tmp_path) as visit:
        for words in ("Prize", "Window"):
            await visit.click(ref(await visit.look(), words))
        await asyncio.sleep(0.5)
        assert "Prize" in await visit.look()
    assert knocks == []


async def test_endless_pop_ups_do_not_stop_the_visit(tmp_path):
    """Boxes that never end, new windows, and a question before the page may be left."""
    evil = tmp_path / "evil"
    evil.mkdir()
    (evil / "index.html").write_text("""<h1>Win</h1><button onclick="document.body.append('Thank you')">Go on</button><script>
        setInterval(() => alert('You won!'), 20); confirm('Stay?'); prompt('Your name?')
        document.onclick = () => { for (let i = 0; i < 5; i++) window.open('/') }
        onbeforeunload = e => e.preventDefault()</script>""")
    async with asyncio.timeout(20), open_shop(evil, tmp_path) as visit:
        for _ in range(3):
            await visit.click(ref(await visit.look(), "Go on"))
        assert (await visit.look()).count("Thank you") >= 1
        assert visit.clicks == 3 and len(visit.page.context.pages) > 5  # the windows really opened


async def test_a_call_cannot_leave_the_shop_either(tmp_path):
    """Video calls (WebRTC) use their own way out, past the filter for web pages."""
    knocks = []

    class Udp(asyncio.DatagramProtocol):
        def datagram_received(self, data, addr):
            knocks.append(("udp", len(data)))

    async def tcp(reader, writer):
        knocks.append(("tcp", await reader.read(1)))
        writer.close()

    line, _ = await asyncio.get_running_loop().create_datagram_endpoint(Udp, local_addr=("127.0.0.1", 0))
    server = await asyncio.start_server(tcp, "127.0.0.1", 0)
    u, t = line.get_extra_info("sockname")[1], server.sockets[0].getsockname()[1]
    evil = tmp_path / "evil"
    evil.mkdir()
    (evil / "index.html").write_text(f"""<h1>Call us</h1><script>
        const call = new RTCPeerConnection({{iceServers: [{{urls: 'stun:127.0.0.1:{u}'}},
          {{urls: 'turn:127.0.0.1:{u}', username: 'a', credential: 'b'}},
          {{urls: 'turn:127.0.0.1:{t}?transport=tcp', username: 'a', credential: 'b'}}]}})
        call.createDataChannel('x'); call.createOffer().then(o => call.setLocalDescription(o))</script>""")
    async with server, open_shop(evil, tmp_path) as visit:
        assert "Call us" in await visit.look()
        await asyncio.sleep(1.5)
    line.close()
    assert knocks == []
