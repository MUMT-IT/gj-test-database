import sqlalchemy
from flask import has_request_context, request
from flask_login import UserMixin, current_user
from sqlalchemy import func
from pgvector.sqlalchemy import Vector
from sqlalchemy_continuum import make_versioned
from sqlalchemy_continuum.plugins import FlaskPlugin
from werkzeug.security import generate_password_hash, check_password_hash
from app import db


def versioning_user_id():
    if has_request_context() and current_user.is_authenticated:
        return current_user.id


def versioning_remote_addr():
    if has_request_context():
        return request.remote_addr


make_versioned(
    plugins=[FlaskPlugin(
        current_user_id_factory=versioning_user_id,
        remote_addr_factory=versioning_remote_addr,
    )],
    user_cls=None,
)

test_specimen_assoc = db.Table('db_test_specimen_assoc_assoc',
                               db.Column('test_id', db.ForeignKey('gj_tests.id'), primary_key=True),
                               db.Column('specimen_id', db.ForeignKey('gj_test_specimens.id'), primary_key=True)
                               )

test_specimen_source_assoc = db.Table('db_test_specimen_source_assoc',
                                      db.Column('test_id', db.ForeignKey('gj_tests.id'), primary_key=True),
                                      db.Column('source_id', db.ForeignKey('gj_test_specimen_sources.id'),
                                                primary_key=True)
                                      )


class GJTest(db.Model):
    __versioned__ = {}
    __tablename__ = 'gj_tests'
    id = db.Column('id', db.Integer, primary_key=True, autoincrement=True)
    test_name = db.Column('test_name', db.String(), info={'label': u'ชื่อการทดสอบ'}, nullable=False)
    code = db.Column('code', db.String(), info={'label': u'รหัส'}, nullable=False)
    desc = db.Column('desc', db.Text(), info={'label': u'ข้อบ่งชี้ในการส่งตรวจ'})
    prepare = db.Column(db.Text(), info={'label': u'การเตรียมผู้ป่วย'})
    created_at = db.Column('created_at', db.DateTime(timezone=True), server_default=func.now())
    solution = db.Column('solution', db.Text(), info={'label': u'วิธีการ/หลักการ'})
    test_date_id = db.Column('test_date_id', db.ForeignKey('gj_test_dates.id'))
    test_date = db.relationship('GJTestDate', backref=db.backref('test_dates', lazy='dynamic'))
    time_period_request_id = db.Column('time_period_request_id', db.ForeignKey('gj_test_time_period_requests.id'))
    time_period_request = db.relationship('GJTestTimePeriodRequest',
                                          backref=db.backref('time_period_requests', lazy='dynamic'))
    waiting_period_id = db.Column('waiting_period_id', db.ForeignKey('gj_test_waiting_periods.id'))
    waiting_period = db.relationship('GJTestWaitingPeriod', backref=db.backref('waiting_periods', lazy='dynamic'))
    reporting_referral_values = db.Column(db.Text(), info={'label': u'การรายงานผลและค่าอ้างอิง'})
    interference_analysis = db.Column(db.Text(), info={'label': u'สิ่งรบกวนต่อการตรวจวิเคราะห์'})
    caution = db.Column(db.Text(), info={'label': u'ข้อควรระวังและอื่นๆ'})
    location_id = db.Column('location_id', db.ForeignKey('gj_test_locations.id'))
    test_location = db.relationship('GJTestLocation', foreign_keys=[location_id],
                                    backref=db.backref('test_locations', lazy='dynamic'))
    drop_off_location_id = db.Column('drop_off_location_id', db.ForeignKey('gj_test_locations.id'))
    drop_off_location = db.relationship('GJTestLocation', foreign_keys=[drop_off_location_id],
                                        backref=db.backref('location_drop_off', lazy='dynamic'))
    specimen_transportation_id = db.Column('specimen_transportation_id',
                                           db.ForeignKey('gj_test_specimen_transportations.id'))
    specimen_transportation = db.relationship('GJTestSpecimenTransportation', foreign_keys=[specimen_transportation_id],
                                              backref=db.backref('specimen_transportations', lazy='dynamic'))
    status = db.Column('status', db.String(), default='Available',
                       info={'label': u'สถานะ', 'choices': [('Available', 'Available'),
                                                            ('Draft', 'Draft')]})
    specimens_source = db.relationship('GJTestSpecimenSource', secondary=test_specimen_source_assoc,
                                       lazy='subquery', backref=db.backref('specimens_sources', lazy=True))
    outsource_lab_test_url = db.Column('outsource_lab_test_url', db.Text())
    request_form_url = db.Column('request_form_url', db.Text())
    updated_at = db.Column('updated_at', db.DateTime(timezone=True), onupdate=func.now())
    updated_by = db.Column('updated_by', db.ForeignKey('users.id'))
    updater = db.relationship('User')
    non_reimbursable_price = db.Column('non_reimbursable_price', db.Numeric(), info={'label': 'ราคาเบิกไม่ได้'})
    reimbursable_price = db.Column('reimbursable_price', db.Numeric(), info={'label': 'ราคาเบิกได้'})

    def to_dict(self):
        return {
            'id': self.id,
            'test_name': self.test_name,
            'code': self.code,
            'desc': self.desc,
            'prepare': self.prepare,
            'waiting_period': self.waiting_period.waiting_time_normal if self.waiting_period else '',
            'solution': self.solution,
            'test_date': self.test_date.test_date if self.test_date else '',
            'reporting_referral_values': self.reporting_referral_values,
            'interference_analysis': self.interference_analysis,
            'caution': self.caution,
            'status': self.status,
            'drop_off_location': self.drop_off_location.location if self.drop_off_location else ''
        }


class GJTestSpecimen(db.Model):
    __tablename__ = 'gj_test_specimens'
    id = db.Column('id', db.Integer, primary_key=True, autoincrement=True)
    specimen = db.Column('specimen', db.String(), info={'label': u'สิ่งส่งตรวจ'})

    def __str__(self):
        return u'{}'.format(self.specimen)

    def to_dict(self):
        return {
            'id': self.specimen,
            'text': self.specimen
        }


class GJTestSpecimenTransportation(db.Model):
    __tablename__ = 'gj_test_specimen_transportations'
    id = db.Column('id', db.Integer, primary_key=True, autoincrement=True)
    specimen_date_time = db.Column('specimen_date_time', db.String(),
                                   info={'label': u'วัน/เวลาการนำส่งสิ่งส่งตรวจ'})

    def __str__(self):
        return u'{}'.format(self.specimen_date_time)

    def to_dict(self):
        return {
            'id': self.specimen_date_time,
            'text': self.specimen_date_time
        }


class GJTestLocation(db.Model):
    __tablename__ = 'gj_test_locations'
    id = db.Column('id', db.Integer, primary_key=True, autoincrement=True)
    location = db.Column('location', db.String(), info={'label': u'สถานที่'})

    def __str__(self):
        return u'{}'.format(self.location)

    def to_dict(self):
        return {
            'id': self.location,
            'text': self.location
        }


class GJTestDate(db.Model):
    __tablename__ = 'gj_test_dates'
    id = db.Column('id', db.Integer, primary_key=True, autoincrement=True)
    test_date = db.Column('test_date', db.String(), info={'label': u'วันที่ทำการทดสอบ'})

    def __str__(self):
        return u'{}'.format(self.test_date)

    def to_dict(self):
        return {
            'id': self.test_date,
            'text': self.test_date
        }


class GJTestTimePeriodRequest(db.Model):
    __tablename__ = 'gj_test_time_period_requests'
    id = db.Column('id', db.Integer, primary_key=True, autoincrement=True)
    time_period_request = db.Column('time_period_request', db.String(),
                                    info={'label': u'ระยะเวลาที่สามารถขอตรวจเพิ่มได้'})

    def __str__(self):
        return u'{}'.format(self.time_period_request)

    def to_dict(self):
        return {
            'id': self.time_period_request,
            'text': self.time_period_request
        }


class GJTestWaitingPeriod(db.Model):
    __tablename__ = 'gj_test_waiting_periods'
    id = db.Column('id', db.Integer, primary_key=True, autoincrement=True)
    waiting_time_normal = db.Column('waiting_time_normal', db.String(), info={'label': u'ระยะเวลารอผล(ปกติ)'})
    waiting_time_urgent = db.Column('waiting_time_urgent', db.String(), info={'label': u'ระยะเวลารอผล(ด่วน)'})

    def __str__(self):
        return u'{}:{}'.format(self.waiting_time_normal, self.waiting_time_urgent)

    def normal_to_dict(self):
        return {
            'id': self.waiting_time_normal,
            'text': self.waiting_time_normal
        }

    def urgent_to_dict(self):
        return {
            'id': self.waiting_time_urgent,
            'text': self.waiting_time_urgent
        }


class GJTestSpecimenQuantity(db.Model):
    __tablename__ = 'gj_test_specimen_quantities'
    id = db.Column('id', db.Integer, primary_key=True, autoincrement=True)
    specimen_quantity = db.Column('specimen_quantity', db.String(), info={'label': u'ปริมาณสิ่งส่งตรวจ'})

    def __str__(self):
        return u'{}'.format(self.specimen_quantity)

    def to_dict(self):
        return {
            'id': self.specimen_quantity,
            'text': self.specimen_quantity
        }


class GJTestSpecimenUnit(db.Model):
    __tablename__ = 'gj_test_specimen_units'
    id = db.Column('id', db.Integer, primary_key=True, autoincrement=True)
    specimens_unit = db.Column('specimens_unit', db.String(), info={'label': u'หน่วย'})

    def __str__(self):
        return u'{}'.format(self.specimens_unit)

    def to_dict(self):
        return {
            'id': self.specimens_unit,
            'text': self.specimens_unit
        }


class GJTestSpecimenContainer(db.Model):
    __tablename__ = 'gj_test_specimen_containers'
    id = db.Column('id', db.Integer, primary_key=True, autoincrement=True)
    specimen_container = db.Column('specimen_container', db.String(), info={'label': u'ภาชนะสิ่งส่งตรวจ'})

    def __str__(self):
        return u'{}'.format(self.specimen_container)

    def to_dict(self):
        return {
            'id': self.specimen_container,
            'text': self.specimen_container
        }


class GJTestSpecimenSource(db.Model):
    __tablename__ = 'gj_test_specimen_sources'
    id = db.Column('id', db.Integer, primary_key=True, autoincrement=True)
    specimens_id = db.Column('specimens_id', db.ForeignKey('gj_test_specimens.id'))
    specimens = db.relationship(GJTestSpecimen)
    specimen_quantity_id = db.Column('specimen_quantity_id', db.ForeignKey('gj_test_specimen_quantities.id'))
    specimen_quantity = db.relationship(GJTestSpecimenQuantity)
    specimen_container_id = db.Column('specimen_container_id', db.ForeignKey('gj_test_specimen_containers.id'))
    specimen_container = db.relationship(GJTestSpecimenContainer)
    specimens_unit_id = db.Column('specimens_unit_id', db.ForeignKey('gj_test_specimen_units.id'))
    specimens_unit = db.relationship(GJTestSpecimenUnit)

    def __str__(self):
        return u'{}:{}'.format(self.specimens, self.specimen_quantity, self.specimen_container, self.specimens_unit)

    def to_tuple(self):
        return str(self.specimens), \
            str(self.specimen_container), \
            str(self.specimen_quantity.specimen_quantity), \
            str(self.specimens_unit.specimens_unit)


class User(UserMixin, db.Model):
    __tablename__ = 'users'
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    email = db.Column(db.String(), unique=True, index=True)
    username = db.Column(db.String(), unique=True)
    is_admin = db.Column('is_admin', db.Boolean(), default=False)
    is_active = db.Column('is_active', db.Boolean(), default=False)
    password_hash = db.Column(db.String())

    def __str__(self):
        return self.username


    def __repr__(self):
        return '<User({username!r})>'.format(username=self.username)

    @property
    def password(self):
        raise AttributeError('password is not a readable attribute')

    @password.setter
    def password(self, password):
        self.password_hash = generate_password_hash(password)

    def verify_password(self, password):
        return check_password_hash(self.password_hash, password)


class LabIncidentCategory(db.Model):
    __tablename__ = 'lab_incident_categories'

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    name = db.Column(db.String(100), unique=True, nullable=False)

    def __str__(self):
        return self.name


class LabIncidentReport(db.Model):
    __tablename__ = 'lab_incident_reports'
    __versioned__ = {
        'exclude': ['embedding', 'embedding_model', 'embedded_at'],
    }
    __table_args__ = (
        db.Index(
            'ix_lab_incident_reports_embedding_hnsw',
            'embedding',
            postgresql_using='hnsw',
            postgresql_ops={'embedding': 'vector_cosine_ops'},
        ),
    )

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    title = db.Column(db.String(200), nullable=False)
    incident_at = db.Column(db.DateTime(timezone=True), nullable=False)
    reported_at = db.Column(db.DateTime(timezone=True), server_default=func.now(), nullable=False)
    location = db.Column(db.String(200))
    category_id = db.Column(db.Integer, db.ForeignKey('lab_incident_categories.id'), nullable=False)
    description = db.Column(db.Text, nullable=False)
    severity = db.Column(db.String(30), nullable=False, default='Low')
    actual_impact = db.Column(db.Text)
    immediate_actions = db.Column(db.Text)
    investigation_findings = db.Column(db.Text)
    root_cause = db.Column(db.Text)
    corrective_actions = db.Column(db.Text)
    action_owner = db.Column(db.String(200))
    action_due_date = db.Column(db.Date)
    action_completed_at = db.Column(db.DateTime(timezone=True))
    status = db.Column(db.String(30), nullable=False, default='Reported')
    reporter_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    reviewer_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    review_notes = db.Column(db.Text)
    closed_at = db.Column(db.DateTime(timezone=True))
    embedding = db.Column(Vector(1024))
    embedding_model = db.Column(db.String(100))
    embedded_at = db.Column(db.DateTime(timezone=True))

    reporter = db.relationship('User', foreign_keys=[reporter_id])
    reviewer = db.relationship('User', foreign_keys=[reviewer_id])
    category = db.relationship('LabIncidentCategory')

    def __str__(self):
        return self.title


sqlalchemy.orm.configure_mappers()
