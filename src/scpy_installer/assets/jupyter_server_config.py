c = get_config()  # noqa: F821 — supplied by Jupyter's configuration loader
c.ServerApp.ip = "127.0.0.1"
c.ServerApp.open_browser = True
c.ServerApp.port_retries = 50
c.MappingKernelManager.default_kernel_name = "spectrochempy"
c.KernelSpecManager.allowed_kernelspecs = {"spectrochempy"}
c.KernelSpecManager.ensure_native_kernel = False
c.MCPExtensionApp.mcp_port = 0

from scpy_installer_save_bridge.mcp_connection import configure_mcp
configure_mcp(c)
