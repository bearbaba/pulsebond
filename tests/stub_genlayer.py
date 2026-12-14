"""Local stub of the GenVM `genlayer` runtime for off-chain tests.

Reproduces only the surface PulseBond uses: storage fields,
gl.message sender/value, gl.message_raw datetime, UserError,
run_nondet_unsafe (leader accepted only when the validator agrees;
disagreement raises, i.e. undetermined with no state change),
scripted exec_prompt responses, scripted web pages, and
emit_transfer accounting against a simulated contract balance.
Real consensus and LLM behaviour are verified on Studionet.
"""

import sys
import types
from datetime import datetime, timezone


class UserError(Exception):
    pass


class Return:
    def __init__(self, calldata):
        self.calldata = calldata


class _ErrorResult:
    def __init__(self, error):
        self.error = error


class Address:
    def __init__(self, value):
        if isinstance(value, Address):
            self._hex = value._hex
        elif isinstance(value, (bytes, bytearray)):
            self._hex = "0x" + bytes(value).hex()
        else:
            text = str(value).strip().lower()
            if not text.startswith("0x"):
                text = "0x" + text
            if len(text) != 42:
                raise ValueError(f"invalid address: {value!r}")
            int(text, 16)
            self._hex = text

    @property
    def as_hex(self):
        return self._hex

    def __eq__(self, other):
        return isinstance(other, Address) and self._hex == other._hex

    def __hash__(self):
        return hash(self._hex)

    def __str__(self):
        return self._hex

    def __repr__(self):
        return f"Address({self._hex})"


class u256(int):
    pass


class TreeMap(dict):
    def __class_getitem__(cls, item):
        return cls


class DynArray(list):
    def __class_getitem__(cls, item):
        return cls


def allow_storage(cls):
    return cls


class _Message:
    def __init__(self):
        self.sender_address = Address(
            "0x0000000000000000000000000000000000000001")
        self.value = u256(0)
        self.contract_address = Address(
            "0x00000000000000000000000000000000000000c0")


class _WebResponse:
    def __init__(self, body):
        self.body = body


class _Runtime:
    def __init__(self):
        self.reset()

    def reset(self):
        self.llm_responses = []
        self.llm_prompts = []
        self.web_pages = {}
        self.transfers = []
        self.contract_balance = 0


RUNTIME = _Runtime()


class _NondetWeb:
    @staticmethod
    def get(url):
        if url not in RUNTIME.web_pages:
            raise RuntimeError(f"no scripted page for {url}")
        return _WebResponse(RUNTIME.web_pages[url].encode("utf-8"))


class _Nondet:
    web = _NondetWeb()

    @staticmethod
    def exec_prompt(prompt, response_format=None):
        RUNTIME.llm_prompts.append(prompt)
        if not RUNTIME.llm_responses:
            raise RuntimeError("no scripted LLM response left")
        return RUNTIME.llm_responses.pop(0)


class _VM:
    UserError = UserError
    Return = Return

    @staticmethod
    def run_nondet_unsafe(leader_fn, validator_fn):
        try:
            leader_result = Return(leader_fn())
        except Exception as exc:
            leader_result = _ErrorResult(exc)
        if not validator_fn(leader_result):
            raise UserError("undetermined: validators disagreed")
        if isinstance(leader_result, _ErrorResult):
            raise leader_result.error
        return leader_result.calldata


class _PayeeInstance:
    def __init__(self, address):
        self.address = address

    def emit_transfer(self, value=None):
        amount = int(value)
        if amount > RUNTIME.contract_balance:
            raise RuntimeError("insufficient contract balance")
        RUNTIME.contract_balance -= amount
        RUNTIME.transfers.append((self.address.as_hex, amount))


class _Evm:
    @staticmethod
    def contract_interface(cls):
        def factory(address):
            return _PayeeInstance(address)
        return factory


class _WriteDecorator:
    def __call__(self, fn):
        return fn

    @staticmethod
    def payable(fn):
        return fn


class _Public:
    write = _WriteDecorator()

    @staticmethod
    def view(fn):
        return fn


class _Storage:
    @staticmethod
    def copy_to_memory(value):
        return value


class Contract:
    def __getattr__(self, name):
        annotations = getattr(type(self), "__annotations__", {})
        if name in annotations:
            ann = annotations[name]
            if ann is TreeMap or (isinstance(ann, type)
                                  and issubclass(ann, TreeMap)):
                value = TreeMap()
            elif ann is DynArray or (isinstance(ann, type)
                                     and issubclass(ann, DynArray)):
                value = DynArray()
            elif ann is u256:
                value = u256(0)
            elif ann is Address:
                value = Address("0x0000000000000000000000000000000000000000")
            elif ann is bool:
                value = False
            elif ann is str:
                value = ""
            else:
                raise AttributeError(name)
            object.__setattr__(self, name, value)
            return value
        raise AttributeError(name)

    @property
    def balance(self):
        return u256(RUNTIME.contract_balance)


class _GL:
    Contract = Contract
    message = _Message()
    message_raw = {}
    nondet = _Nondet()
    vm = _VM()
    evm = _Evm()
    public = _Public()
    storage = _Storage()


gl = _GL()


def install():
    module = types.ModuleType("genlayer")
    module.gl = gl
    module.Address = Address
    module.TreeMap = TreeMap
    module.DynArray = DynArray
    module.allow_storage = allow_storage
    module.u256 = u256
    module.UserError = UserError
    module.__all__ = ["gl", "Address", "TreeMap", "DynArray",
                      "allow_storage", "u256", "UserError"]
    sys.modules["genlayer"] = module
    return module


def set_sender(address_hex):
    gl.message.sender_address = Address(address_hex)


def set_value(wei):
    gl.message.value = u256(wei)
    RUNTIME.contract_balance += int(wei)


def set_now(unix_seconds):
    dt = datetime.fromtimestamp(unix_seconds, tz=timezone.utc)
    gl.message_raw["datetime"] = dt.isoformat()


def script_llm(*responses):
    RUNTIME.llm_responses = list(responses)


def script_page(url, text):
    RUNTIME.web_pages[url] = text


def reset():
    RUNTIME.reset()
    gl.message_raw.clear()
    gl.message.value = u256(0)
