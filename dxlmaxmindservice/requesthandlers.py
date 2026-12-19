from __future__ import absolute_import
import ipaddress
import logging
import socket

from dxlbootstrap.util import MessageUtils
from dxlclient.callbacks import RequestCallback
from dxlclient.message import Response, ErrorResponse


# Configure local logger
logger = logging.getLogger(__name__)


class MaxMindHostLookupRequestCallback(RequestCallback):
    """
    Request callback for looking up IPs in the MaxMind geolocation database
    """

    #: The host request parameter
    _PARAM_HOST = "host"

    def __init__(self, app):
        """
        Constructor parameters:

        :param app: The application this handler is associated with
        """
        super(MaxMindHostLookupRequestCallback, self).__init__()
        self._app = app

    @staticmethod
    def _resolve_ip(target):
        """
        Resolves a hostname, IPv4 literal, or IPv6 literal (optionally
        bracketed) to an IP address string.
        """
        if not isinstance(target, str):
            raise ValueError("Host parameter must be a string")
        host = target.strip()
        if not host:
            raise ValueError("Host parameter must not be empty")
        if host.startswith("[") and host.endswith("]"):
            host = host[1:-1]
        try:
            return str(ipaddress.ip_address(host))
        except ValueError:
            pass
        addr_info = socket.getaddrinfo(host, None)
        if not addr_info:
            raise socket.gaierror("Unable to resolve host: '{0}'".format(target))
        return addr_info[0][4][0]

    def on_request(self, request):
        """
        Invoked when a request message is received.

        :param request: The request message
        """
        # Handle request
        logger.info("Request received on topic: '%s' with payload: '%s'",
                    request.destination_topic,
                    MessageUtils.decode_payload(request))

        try:
            # Retrieve the parameters from the request
            params = MessageUtils.json_payload_to_dict(request)
            if not isinstance(params, dict):
                raise ValueError("Request payload must be a JSON object")

            if self._PARAM_HOST not in params:
                raise Exception("Required parameter not specified: '{0}'".format(self._PARAM_HOST))


            target = params[self._PARAM_HOST]

            ipaddr = self._resolve_ip(target)

            logger.debug("IP to be located: %s", ipaddr)
            # Lookup the IP/host
            results = self._app.database.lookup_ip(ipaddr)
            logger.debug(results)

            # Create response
            res = Response(request)

            # Set payload
            MessageUtils.dict_to_json_payload(res, results or {})

            # Send response
            self._app.client.send_response(res)

        except Exception as ex:
            logger.exception("Error handling request")
            err_res = ErrorResponse(request, error_code=0,
                                    error_message=MessageUtils.encode(str(ex)))
            self._app.client.send_response(err_res)
