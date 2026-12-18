"""Необязательная проверка движка с компьютера, где установлен Docker."""

import docker

if __name__ == "__main__":
    try:
        client = docker.from_env(timeout=5)
        try:
            print("Docker Engine", client.version()["Version"])
        finally:
            client.close()
    except docker.errors.DockerException:
        raise SystemExit(
            "Не удалось подключиться к Docker. Проверьте Docker Desktop и DOCKER_HOST."
        ) from None
