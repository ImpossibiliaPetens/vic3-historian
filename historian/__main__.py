import sys

if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "mcp":  # 单独处理，启动更快
        from .mcp_server import serve
        serve()
    else:
        from .cli import main
        sys.exit(main())
