"""

"""

import os

from flask import Flask, url_for, redirect, request, Blueprint
from flask_babel import Babel
from flask_cors import CORS
from flask_jwt_extended import JWTManager
from flask_login import LoginManager, login_user, logout_user, current_user
from flask_wtf.csrf import CSRFProtect, CSRFError
from flask_mail import Mail
from wtforms.validators import ValidationError, DataRequired
from wtforms import StringField, PasswordField
import wtforms
from flask_admin import Admin, AdminIndexView, expose, helpers
from flask_admin.contrib.sqla import ModelView
from flask_migrate import Migrate

from sqlalchemy import event
from sat_biblio_server.database.db_manager import db, update_date_derniere_modification, \
    completer_editeur_normalise
# from sat_biblio_server.database.books import EmpruntLivreDB, EnregistrementDB,
# AuthorDB, ReferenceBibliographiqueLivreDB
from sat_biblio_server.database.books_2023 import EmpruntLivre2023DB, Enregistrement2023DB, \
    Author2023DB, ReferenceBibliographiqueLivre2023DB, HelperAuthorBook2023
from sat_biblio_server.database.users import UserDB
from sat_biblio_server.database.events import LogEventDB
from sat_biblio_server.database.imports import ImportDB, ImportedItemsDB
from sat_biblio_server.database.fonds_prives import FondsPriveDB, ElementFondsPriveDB, RevisionDB
from sat_biblio_server.utils import json_result
from sat_biblio_server.limiter import limiter, LOGIN_LIMIT


PACKDIR = os.path.abspath(os.path.dirname(__file__))


babel = Babel()
lm = LoginManager()
# lm.login_view = 'main.index'

csrf = CSRFProtect()
mail = Mail()
migrate = Migrate()
cors = CORS()
jwt = JWTManager()


# region admin
class SatAdminModelView(ModelView):
    page_size = 50  # the number of entries to display on the list view
    column_exclude_list = ['password', ]

    def is_accessible(self):
        # print(current_user.is_active)
        # print(current_user.is_authenticated)

        # return True
        if not current_user.is_active or not current_user.is_authenticated:
            return False

        if hasattr(current_user, "is_admin"):
            # if current_user.is_admin or current_user.email == "clem@clementbesnier.fr":
            if current_user.is_admin:
                return True
        return False

    def inaccessible_callback(self, name, **kwargs):
        # redirect to login page if user doesn't have access
        return redirect(url_for('admin.login_view', next=request.url))


class FondsPriveAdminView(SatAdminModelView):
    column_exclude_list = ["notice", "texte_source", "conditions_acces"]
    column_searchable_list = ["code", "donateur"]
    form_excluded_columns = ["elements"]


class FondsPriveElementAdminView(SatAdminModelView):
    # Les textes longs et la liste des enfants alourdissent inutilement la liste.
    column_exclude_list = ["description", "texte_source"]
    column_searchable_list = ["code", "intitule"]
    form_excluded_columns = ["enfants"]


class RevisionAdminView(SatAdminModelView):
    # L'historique ne se modifie pas à la main.
    can_create = False
    can_edit = False
    can_delete = False
    column_exclude_list = ["donnees"]


class AdminLoginForm(wtforms.Form):
    email = StringField(validators=[DataRequired()])
    password = PasswordField(validators=[DataRequired()])

    def validate_password(self, field):
        # WTForms appelle validate_<champ> : ce validateur doit porter le nom
        # d'un champ existant, sinon il n'est jamais exécuté. Même message que
        # l'e-mail soit inconnu ou le mot de passe faux, pour ne pas révéler
        # quels comptes existent.
        user = self.get_user()
        if user is None or not user.verify_password(field.data):
            raise ValidationError("Identifiant ou mot de passe incorrect.")

    def get_user(self):
        return db.session.query(UserDB).filter_by(email=self.email.data).first()


class RegistrationForm(wtforms.Form):
    login = wtforms.fields.StringField(validators=[DataRequired()])
    email = wtforms.fields.StringField()
    password = wtforms.fields.PasswordField(validators=[DataRequired()])

    def validate_login(self, field):
        if db.session.query(UserDB).filter_by(email=self.login.data).count() > 0:
            raise wtforms.validators.ValidationError('Duplicate username')


class MyAdminIndexView(AdminIndexView):

    @expose('/')
    def index(self):
        if not current_user.is_authenticated:
            return redirect(url_for('admin.login_view'))
        return super().index()

    @expose('/login/', methods=('GET', 'POST'))
    @limiter.limit(LOGIN_LIMIT, methods=["POST"])
    def login_view(self):
        # handle user login
        form = AdminLoginForm(request.form)
        if helpers.validate_form_on_submit(form):
            user = form.get_user()
            if user is not None and user.verify_password(form.password.data):
                login_user(user)
        elif request.method == "POST":
            # Import local : log_manager importe ce module.
            from sat_biblio_server.managers.log_manager import LogEventManager
            LogEventManager(db).add_login_failure_event(form.email.data, request.remote_addr, "flask-admin")

        if current_user.is_authenticated:
            return redirect(url_for('admin.index'))
        self._template_args['form'] = form
        return super().index()

    @expose('/logout/')
    def logout_view(self):
        logout_user()
        return redirect(url_for('admin.index'))
# endregion


sat_biblio = Blueprint('sat_biblio', __name__)


def create_app(config):
    """Create an application instance."""
    app = Flask(__name__)
    app.config.from_object(config)
    app.secret_key = config.SECRET_KEY

    @app.errorhandler(404)
    def page_not_found(e):
        return json_result(False, message="404"), 404  # ("page_inconnue.html"), 400

    @app.errorhandler(500)
    def internal_server_error(e):
        return json_result(False, message="500"), 500  # "500.html"), 500

    @app.after_request
    def add_security_headers(response):
        # L'API renvoie du JSON et les pages Flask-Admin : rien ne doit être
        # interprété avec un autre type, ni affiché dans un cadre.
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        if request.is_secure:
            response.headers.setdefault("Strict-Transport-Security", "max-age=31536000")
        return response

    @app.errorhandler(429)
    def too_many_requests(e):
        return json_result(False, message="Trop de tentatives. Merci de réessayer plus tard."), 429

    @app.errorhandler(CSRFError)
    def csrf_error(reason):
        return json_result(False, message="Problème de CSRF - 400")

    @app.route("/bad_request")
    def bad_json_request():
        return json_result(False)

    # @app.after_request
    # def add_cors_headers(response):
    #     r = request.referrer
    #     logging.error("cors bizarre")
    #     response.headers.add('Access-Control-Allow-Origin', "*")
    #     # if r is not None:
    #     #     response.headers.add('Access-Control-Allow-Origin', "*")
    #     # response.headers.add('Access-Control-Allow-Origin', request.headers.get('Origin', 'http://127.0.0.1:5000'))
    #     return response

    # initialize extensions
    db.init_app(app)

    event.listen(Author2023DB, 'before_update', update_date_derniere_modification)
    event.listen(ReferenceBibliographiqueLivre2023DB, 'before_update', update_date_derniere_modification)
    event.listen(Enregistrement2023DB, 'before_update', update_date_derniere_modification)
    event.listen(ReferenceBibliographiqueLivre2023DB, 'before_insert', completer_editeur_normalise)
    event.listen(ReferenceBibliographiqueLivre2023DB, 'before_update', completer_editeur_normalise)
    event.listen(FondsPriveDB, 'before_update', update_date_derniere_modification)
    event.listen(ElementFondsPriveDB, 'before_update', update_date_derniere_modification)

    # login manager for admin
    lm.init_app(app)
    babel.init_app(app)
    csrf.init_app(app)
    cors.init_app(app, resources={r"/*": {
        "origins": app.config.get("CORS_ORIGINS", "*"),
        "methods": app.config.get("CORS_METHODS", ["GET", "HEAD", "POST", "OPTIONS", "PUT", "PATCH", "DELETE"]),
        "allow_headers": ["Content-Type", "Authorization", "X-CSRF-TOKEN-ACCESS", "X-CSRF-TOKEN-REFRESH"],
        "expose_headers": app.config.get("CORS_EXPOSE_HEADERS", ["Content-Type"]),
        "supports_credentials": True,
        "send_wildcard": False
    }})
    mail.init_app(app)
    jwt.init_app(app)
    limiter.init_app(app)

    # admin page
    admin = Admin(app, "Administration",
                  base_template="admin/index.html",
                  index_view=MyAdminIndexView(),
                  template_mode="bootstrap3")
    admin.add_view(SatAdminModelView(UserDB, db.session))
    # admin.add_view(SatAdminModelView(AuthorDB, db.session))
    admin.add_view(SatAdminModelView(Author2023DB, db.session))
    # admin.add_view(SatAdminModelView(EnregistrementDB, db.session))
    admin.add_view(SatAdminModelView(Enregistrement2023DB, db.session))
    # admin.add_view(SatAdminModelView(ReferenceBibliographiqueArticleDB, db.session))
    # admin.add_view(SatAdminModelView(ReferenceBibliographiqueLivreDB, db.session))
    admin.add_view(SatAdminModelView(ReferenceBibliographiqueLivre2023DB, db.session))
    admin.add_view(SatAdminModelView(EmpruntLivre2023DB, db.session))
    admin.add_view(SatAdminModelView(ImportDB, db.session))
    admin.add_view(SatAdminModelView(ImportedItemsDB, db.session))
    admin.add_view(SatAdminModelView(LogEventDB, db.session))
    admin.add_view(FondsPriveAdminView(FondsPriveDB, db.session, category="Fonds privés"))
    admin.add_view(FondsPriveElementAdminView(ElementFondsPriveDB, db.session, category="Fonds privés"))
    admin.add_view(RevisionAdminView(RevisionDB, db.session, category="Fonds privés"))

    # migration
    migrate.init_app(app, db)

    @lm.user_loader
    def load_user(user_id):
        return UserDB.query.get(user_id)

    # import blueprints
    from sat_biblio_server.routes import sat_biblio
    sat_biblio.config = config

    # @sat_biblio.after_request
    # def after_request(response):
    # if config.ENV == "production":
    # response.headers.add("Access-Control-Allow-Origin", "https://satbiblio.clementbesnier.eu")
    # else:
    # response.headers.add("Access-Control-Allow-Origin", "http://localhost:5000")
    # #header["Access-Control-Allow-Credentials'"] = "Origin, X-Requested-With, Content-Type, Accept"
    # response.headers.add("Access-Control-Allow-Credentials", "true")
    # response.headers.add("Access-Control-Allow-Headers", "Content-Type")
    # response.headers.add("Access-Control-Allow-Headers", "x-csrf-token")
    # response.headers.add("Access-Control-Allow-Methods", "GET,POST,DELETE,PUT,OPTIONS")
    # return response

    app.register_blueprint(sat_biblio)
    # print("application lancée")
    # app.secret_key = "Essai"
    # for i in app.url_map.iter_rules():
    #     print(i)
    return app
