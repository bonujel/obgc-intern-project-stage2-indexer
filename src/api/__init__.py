"""
API模块
提供RESTful API服务
"""
from .server import app, run_server

__all__ = ['app', 'run_server']
