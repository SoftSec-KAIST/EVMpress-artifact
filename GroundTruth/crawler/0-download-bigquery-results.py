import os
import sys
import yaml

#### DO **NOT** directly fix these variables. Use configuration file instead.

bigquery_dir = ''
bigquery_url = ''
bigquery_url_num = 0

####

def init(config_path):
    global bigquery_dir, bigquery_url, bigquery_url_num

    # Load configuration variables
    with open(config_path) as f:
        config = yaml.load(f, Loader=yaml.FullLoader)
    bigquery_dir = config['bigquery_dir']
    bigquery_url = config['bigquery_url']
    bigquery_url_num = config['bigquery_url_num']

    # Init directories
    os.system('mkdir -p %s' % bigquery_dir)

# Assumptions:
# 1. Use Google Cloud Storage to export Google Bigquery data
# 2. When exporting data, the data should be gzip-compressed
def download_bigquery_data():
    for i in range(bigquery_url_num):
        url = bigquery_url + '%012d' % i
        data_path = os.path.join(bigquery_dir, 'evm-%03d.gz' % i)
        cmd = 'wget -O %s %s' % (data_path, url)
        os.system(cmd)
        cmd = 'gzip -d %s' % data_path
        os.system(cmd)

def main(config_path):
    init(config_path)
    download_bigquery_data()

if __name__ == '__main__':
    config_path = sys.argv[1]
    main(config_path)
