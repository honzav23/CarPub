import schedule
import time
import os
import argparse
import subprocess
import sys

# Deno API process; when it dies (e.g. OTP unreachable at boot), the wrapper exits
# so that Docker (restart: unless-stopped) restarts the whole container
api_process = None

script_dir = os.path.dirname(os.path.abspath(__file__))

def run_server(dev_mode, skip):
    '''
    Function that runs the script for getting the transfer stops
    and then runs the backend server
    :param dev_mode: Development mode used
    :param skip: Skip getting the transfer stops
    :return:
    '''
    global api_process
    if api_process is not None and api_process.poll() is None:
        api_process.terminate()
        try:
            api_process.wait(timeout=30)
        except subprocess.TimeoutExpired:
            api_process.kill()
            api_process.wait()

    # First get all the transfer stops
    if not skip:
        os.system(f'python3 {script_dir}/getTransferStops.py')

    api_path = os.path.join(script_dir, '..')
    api_path = os.path.normpath(api_path)

    # The env file is optional: on the server the variables come from docker compose (env_file: .env)
    # and the file is kept out of the image (.dockerignore)
    env_file = os.path.join(api_path, '.env.dev' if dev_mode else '.env.prod')
    env_arg = [f'--env-file={env_file}'] if os.path.isfile(env_file) else []
    api_process = subprocess.Popen(["deno", "--allow-all", *env_arg, f'{api_path}/api.ts'])

def main():
    dev_mode = True
    skip = False
    parser = argparse.ArgumentParser()
    parser.add_argument('--dev', required=False, help='Development mode', action='store_true')
    parser.add_argument('--prod', required=False, help='Production mode', action='store_true')
    parser.add_argument('--skip-transfer-points', required=False, help='Skip getting transfer points phase', action='store_true')
    args = parser.parse_args()
    if args.dev:
        dev_mode = True
    if args.prod:
        dev_mode = False
    if args.skip_transfer_points:
        skip = True

    run_server(dev_mode, skip)

    # Refetch the transfer stops every day at 2:00
    schedule.every().day.at("02:00").do(run_server, dev_mode, skip)
    while True:
        schedule.run_pending()
        if api_process.poll() is not None:
            print(f'initServer: deno API exited with code {api_process.returncode}, exiting', flush=True)
            sys.exit(1)
        time.sleep(30)


if __name__ == '__main__':
    main()