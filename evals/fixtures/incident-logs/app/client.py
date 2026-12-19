import configparser


def pool_size(path: str = "config/settings.ini") -> int:
    cfg = configparser.ConfigParser()
    cfg.read(path)
    return cfg.getint("payments", "pool_size")
