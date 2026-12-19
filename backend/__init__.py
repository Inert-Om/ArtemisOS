import os
import sys

from flask import Flask, render_template

def resource_path(rel_path: str) -> str:
    base = getattr(sys, "_MEIPASS", os.path.abspath("."))
    return os.path.join(base, rel_path)

def create_app():
    static_dir = resource_path(os.path.join("backend", "static"))
    # create and configure the app
    app = Flask(
        __name__, 
        template_folder=static_dir,
        static_folder=static_dir,
        static_url_path='/'
    )
    app.config.from_mapping(
        SECRET_KEY='dev',
    )

    from . import api
    app.register_blueprint(api.bp)

    @app.route('/')
    def hello():
        return render_template('index.html')

    return app