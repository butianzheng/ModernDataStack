"""DB2 连接管理"""
import logging

logger = logging.getLogger("offline_data_platform")


class DB2Client:
    """DB2 数据库连接管理"""

    def __init__(self, config: dict):
        self.host = config["host"]
        self.port = config["port"]
        self.database = config["database"]
        self.user = config["user"]
        self.password = config["password"]
        self.schema = config.get("schema", "")
        self._conn = None

    def connect(self):
        import ibm_db
        import ibm_db_dbi
        conn_str = (
            f"DATABASE={self.database};"
            f"HOSTNAME={self.host};"
            f"PORT={self.port};"
            f"PROTOCOL=TCPIP;"
            f"UID={self.user};"
            f"PWD={self.password};"
        )
        ibm_conn = ibm_db.connect(conn_str, "", "")
        self._conn = ibm_db_dbi.Connection(ibm_conn)
        logger.info(f"DB2 连接成功: {self.host}:{self.port}/{self.database}")
        return self._conn

    def close(self):
        if self._conn:
            self._conn.close()
            self._conn = None

    def get_connection(self):
        if self._conn is None:
            self.connect()
        return self._conn
