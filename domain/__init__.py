"""行迟 · 行李延运条款检索纠偏。按命令和资源名称注册业务入口。"""
from domain import issue_handler
from domain import ask_handler
from domain import lookup_handler
from domain import adjudicate_handler
from domain import mine_handler

ACTIONS = {
    'issue': issue_handler,
    'ask': ask_handler,
    'lookup': lookup_handler,
    'adjudicate': adjudicate_handler,
    'mine': mine_handler,
}
TABLES = {module.TABLE: module.Model for module in ACTIONS.values()}
NAME = '行迟 · 行李延运条款检索纠偏'
