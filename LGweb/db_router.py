class MongoRouter:
    mongodb_apps = {"job_mongo"}
    mongo_db_alias = "mongo"
    default_db_alias = "default"

    def db_for_read(self, model, **hints):
        if model._meta.app_label in self.mongodb_apps:
            return self.mongo_db_alias
        return self.default_db_alias

    def db_for_write(self, model, **hints):
        if model._meta.app_label in self.mongodb_apps:
            return self.mongo_db_alias
        return self.default_db_alias

    def allow_relation(self, obj1, obj2, **hints):
        # Allow only if both from same DB
        obj1_in_mongo = obj1._meta.app_label in self.mongodb_apps
        obj2_in_mongo = obj2._meta.app_label in self.mongodb_apps
        return obj1_in_mongo == obj2_in_mongo

    def allow_migrate(self, db, app_label, model_name=None, **hints):
        # 禁止 Django 在 Mongo 上迁移
        if app_label in self.mongodb_apps:
            return False
        # 其余 app 只有 SQL 才迁移
        return db == self.default_db_alias
