import tornado.web
import tornado.log
import tornado.options
import tornado.httpclient
import logging
import json
import urllib.parse

class BaseHandler(tornado.web.RequestHandler):
    def set_default_headers(self):
        self.set_header("Access-Control-Allow-Origin", "*")
        self.set_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.set_header("Access-Control-Allow-Headers", "Content-Type")

    def write_json(self, obj, status_code=200):
        self.set_header("Content-Type", "application/json")
        self.set_status(status_code)
        self.write(json.dumps(obj))

    def options(self, *args, **kwargs):
        self.set_status(204)
        self.finish()

    async def _fetch_json(self, url, method="GET", body=None):
        """Helper to call internal services. Returns (status_code, parsed_json_or_None)."""
        http_client = tornado.httpclient.AsyncHTTPClient()
        try:
            request = tornado.httpclient.HTTPRequest(
                url=url,
                method=method,
                body=body,
                headers={"Content-Type": "application/x-www-form-urlencoded"} if body else None,
                request_timeout=10,
            )
            response = await http_client.fetch(request, raise_error=False)
        except Exception as e:
            logging.exception("Error while calling {}".format(url))
            return 500, None

        if response.body:
            try:
                parsed = json.loads(response.body.decode("utf-8"))
            except ValueError:
                parsed = None
        else:
            parsed = None
        return response.code, parsed


class PingHandler(BaseHandler):
    async def get(self):
        self.write("pong!")


# /public-api/listings
class PublicListingsHandler(BaseHandler):
    async def get(self):
        # Parsing pagination params
        page_num = self.get_argument("page_num", 1)
        page_size = self.get_argument("page_size", 10)
        try:
            page_num = int(page_num)
        except:
            self.write_json({"result": False, "errors": "invalid page_num"}, status_code=400)
            return

        try:
            page_size = int(page_size)
        except:
            self.write_json({"result": False, "errors": "invalid page_size"}, status_code=400)
            return

        # Parsing user_id param
        user_id = self.get_argument("user_id", None)
        if user_id is not None:
            try:
                user_id = int(user_id)
            except:
                self.write_json({"result": False, "errors": "invalid user_id"}, status_code=400)
                return

        # Building query string for listing service
        query = {"page_num": page_num, "page_size": page_size}
        if user_id is not None:
            query["user_id"] = user_id
        url = "{}/listings?{}".format(
            self.settings["listing_service_url"], urllib.parse.urlencode(query)
        )

        status, data = await self._fetch_json(url)
        if status != 200 or data is None or data.get("result") is not True:
            self.write_json({"result": False, "errors": ["Error while fetching listings"]}, status_code=502)
            return

        listings = data.get("listings", [])

        # Enrich listings with user objects (fetch each unique user once)
        user_cache = {}
        for listing in listings:
            uid = listing.get("user_id")
            if uid not in user_cache:
                u_status, u_data = await self._fetch_json(
                    "{}/users/{}".format(self.settings["user_service_url"], uid)
                )
                if u_status == 200 and u_data and u_data.get("result") is True:
                    user_cache[uid] = u_data.get("user")
                else:
                    user_cache[uid] = None
            listing["user"] = user_cache[uid]

        self.write_json({"result": True, "listings": listings})

    async def post(self):
        try:
            payload = json.loads(self.request.body.decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            self.write_json({"result": False, "errors": "invalid JSON body"}, status_code=400)
            return

        # Validating required fields
        errors = []
        user_id = payload.get("user_id")
        listing_type = payload.get("listing_type")
        price = payload.get("price")

        if not isinstance(user_id, int):
            errors.append("invalid user_id")
        if listing_type not in {"rent", "sale"}:
            errors.append("invalid listing_type. Supported values: 'rent', 'sale'")
        if not isinstance(price, int) or price < 1:
            errors.append("invalid price. Must be an integer greater than 0")

        if errors:
            self.write_json({"result": False, "errors": errors}, status_code=400)
            return

        # Verify the user exists in user service before creating the listing
        u_status, u_data = await self._fetch_json(
            "{}/users/{}".format(self.settings["user_service_url"], user_id)
        )
        if u_status != 200 or not u_data or u_data.get("result") is not True:
            self.write_json({"result": False, "errors": ["user not found"]}, status_code=404)
            return

        # Forward to listing service
        body = urllib.parse.urlencode({
            "user_id": user_id,
            "listing_type": listing_type,
            "price": price,
        })
        status, data = await self._fetch_json(
            "{}/listings".format(self.settings["listing_service_url"]),
            method="POST",
            body=body,
        )
        if status != 200 or data is None or data.get("result") is not True:
            self.write_json({"result": False, "errors": ["Error while creating listing"]}, status_code=502)
            return

        self.write_json({"listing": data.get("listing")})


# /public-api/users
class PublicUsersHandler(BaseHandler):
    async def get(self):
        # Parsing pagination params
        page_num = self.get_argument("page_num", 1)
        page_size = self.get_argument("page_size", 10)
        try:
            page_num = int(page_num)
        except:
            self.write_json({"result": False, "errors": "invalid page_num"}, status_code=400)
            return

        try:
            page_size = int(page_size)
        except:
            self.write_json({"result": False, "errors": "invalid page_size"}, status_code=400)
            return

        query = urllib.parse.urlencode({"page_num": page_num, "page_size": page_size})
        status, data = await self._fetch_json(
            "{}/users?{}".format(self.settings["user_service_url"], query)
        )
        if status != 200 or data is None or data.get("result") is not True:
            self.write_json({"result": False, "errors": ["Error while fetching users"]}, status_code=502)
            return

        self.write_json({"result": True, "users": data.get("users", [])})

    async def post(self):
        try:
            payload = json.loads(self.request.body.decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            self.write_json({"result": False, "errors": "invalid JSON body"}, status_code=400)
            return

        name = payload.get("name")
        if not isinstance(name, str) or name.strip() == "":
            self.write_json({"result": False, "errors": ["name is required"]}, status_code=400)
            return

        body = urllib.parse.urlencode({"name": name.strip()})
        status, data = await self._fetch_json(
            "{}/users".format(self.settings["user_service_url"]),
            method="POST",
            body=body,
        )
        if status != 200 or data is None or data.get("result") is not True:
            self.write_json({"result": False, "errors": ["Error while creating user"]}, status_code=502)
            return

        self.write_json({"user": data.get("user")})


def make_app(options):
    app = tornado.web.Application(
        [
            (r"/public-api/ping", PingHandler),
            (r"/public-api/listings", PublicListingsHandler),
            (r"/public-api/users", PublicUsersHandler),
        ],
        debug=options.debug,
        listing_service_url=options.listing_service_url,
        user_service_url=options.user_service_url,
    )
    return app

if __name__ == "__main__":
    # Define settings/options for the web app
    tornado.options.define("port", default=6002)
    tornado.options.define("debug", default=True)
    tornado.options.define("listing_service_url", default="http://localhost:6000")
    tornado.options.define("user_service_url", default="http://localhost:6001")

    # Read settings/options from command line
    tornado.options.parse_command_line()

    # Access the settings defined
    options = tornado.options.options

    # Create web app
    app = make_app(options)
    app.listen(options.port)
    logging.info(
        "Starting public API service. PORT: {}, LISTING_SERVICE: {}, USER_SERVICE: {}".format(
            options.port, options.listing_service_url, options.user_service_url
        )
    )

    # Start event loop
    tornado.ioloop.IOLoop.instance().start()
