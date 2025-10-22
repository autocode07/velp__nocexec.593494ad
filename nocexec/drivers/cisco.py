"""
Driver classes for cisco devices.

  - IOS - driver for cisco IOS operating system
"""

import logging
from nocexec.drivers.base import NOCExecDriver
from nocexec.exception import SSHClientError, TelnetClientError, \
    NOCExecError, SSHClientExecuteCmdError, TelnetClientExecuteCmdError


LOG = logging.getLogger('nocexec.drivers.cisco')

__all__ = ['IOSError', 'IOSCommandError', 'IOS']


class IOSError(NOCExecError):
    """
    The base exception class for Cisco IOS driver
    """
    pass


class IOSCommandError(IOSError):
    """
    The exception class for command errors
    """
    pass


class IOS(NOCExecDriver):
    """
    A driver class for connecting to Cisco IOS devices using the SSH or Telnet
    protocol and executing commands.

        :param device: domain or ip address of device (default: "")
        :param login: username for authorization on device (default: "")
        :param password: password for authorization on device (default: "")
        :param port: port number for connection (default: 22)
        :param timeout: timeout waiting for connection (default: 5)
        :param protocol: use protocol ('ssh' or 'telnet') for
                         connection (default: "ssh")
        :type device: string
        :type login: string
        :type password: string
        :type port: int
        :type timeout: int
        :type protocol: string

    :Example:

    >>> from nocexec.drivers.cisco import IOS
    >>> with IOS("192.168.0.1", "user", "password") as cli:
    ...     for l in cli.view("show system mtu"):
    ...         print(l)
    ['', 'System MTU size is 1500 bytes', 'System Jumbo MTU size is 1500
    bytes', 'System Alternate MTU size is 1500 bytes', 'routing MTU size is
    1500 bytes']

    .. seealso:: :class:`nocexec.drivers.juniper.JunOS` and
                 :class:`nocexec.drivers.extreme.XOS`
    .. note::
        raises exceptions inherited from IOSError exception
    """

    def __init__(self, *args, **kwargs):
        super(IOS, self).__init__(*args, **kwargs)
        self._in_config_mode = False
        self._privileged_mode = False

    def _prepare_shell(self):
        try:
            # Send initial commands to prepare the shell
            self.client.execute_cmd("terminal length 0")
            self.client.execute_cmd("terminal width 0")
        except (SSHClientExecuteCmdError, TelnetClientExecuteCmdError) as e:
            LOG.warning("Failed to prepare shell: %s", str(e))

    def _enable_privileged(self):
        if not self._privileged_mode:
            try:
                result = self.client.execute_cmd("enable")
                if "Password:" in result:
                    # If enable password is required, send the same password
                    self.client.execute_cmd(self.password)
                self._privileged_mode = True
            except (SSHClientExecuteCmdError, TelnetClientExecuteCmdError) as e:
                raise IOSError("Failed to enable privileged mode: %s" % str(e))

    def _disable_privileged(self):
        if self._privileged_mode:
            try:
                self.client.execute_cmd("disable")
                self._privileged_mode = False
            except (SSHClientExecuteCmdError, TelnetClientExecuteCmdError) as e:
                raise IOSError("Failed to disable privileged mode: %s" % str(e))

    def _enter_config(self):
        if not self._in_config_mode:
            self._enable_privileged()
            try:
                self.client.execute_cmd("configure terminal")
                self._in_config_mode = True
            except (SSHClientExecuteCmdError, TelnetClientExecuteCmdError) as e:
                raise IOSError("Failed to enter configuration mode: %s" % str(e))

    def _exit_config(self):
        if self._in_config_mode:
            try:
                self.client.execute_cmd("exit")
                self._in_config_mode = False
            except (SSHClientExecuteCmdError, TelnetClientExecuteCmdError) as e:
                raise IOSError("Failed to exit configuration mode: %s" % str(e))

    def connect(self):
        try:
            super(IOS, self).connect()
            self._prepare_shell()
        except (SSHClientError, TelnetClientError) as e:
            raise IOSError("Connection failed: %s" % str(e))

    def edit(self, command):
        if not self.client:
            raise IOSError("Connection not established")
        
        self._enter_config()
        
        try:
            result = self.client.execute_cmd(command)
            # Check for common IOS error indicators
            lines = result.split('\n')
            for line in lines:
                line = line.strip()
                if line.startswith('%') and ('Invalid' in line or 'Error' in line or 'Unknown' in line):
                    raise IOSCommandError("Command error: %s" % line)
            
            return [line.strip() for line in lines if line.strip()]
            
        except (SSHClientExecuteCmdError, TelnetClientExecuteCmdError) as e:
            raise IOSCommandError("Command execution failed: %s" % str(e))

    def view(self, command):
        if not self.client:
            raise IOSError("Connection not established")
        
        self._exit_config()
        
        try:
            result = self.client.execute_cmd(command)
            # Check for common IOS error indicators
            lines = result.split('\n')
            for line in lines:
                line = line.strip()
                if line.startswith('%') and ('Invalid' in line or 'Error' in line or 'Unknown' in line):
                    raise IOSCommandError("Command error: %s" % line)
            
            return [line.strip() for line in lines if line.strip()]
            
        except (SSHClientExecuteCmdError, TelnetClientExecuteCmdError) as e:
            raise IOSCommandError("Command execution failed: %s" % str(e))

    def save(self):
        try:
            if not self.client:
                return False
            
            self._exit_config()
            self._enable_privileged()
            
            result = self.client.execute_cmd("copy running-config startup-config")
            
            # Handle confirmation prompt if present
            if "Destination filename" in result or "[startup-config]?" in result:
                self.client.execute_cmd("")  # Press enter to confirm
            
            return True
            
        except Exception as e:
            LOG.error("Failed to save configuration: %s", str(e))
            return False
