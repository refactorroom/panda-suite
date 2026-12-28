from unittest.mock import MagicMock

from service import submit

store = MagicMock()
submit("3", store)
store.__setitem__.assert_any_call("quantity", 3)
