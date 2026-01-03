import pandas as pd
import csv

class DataManager:
    def __init__(self):
        self.df = None
        self.csv_path = None

    def load_csv(self, path):
        self.csv_path = path
        self.df = pd.read_csv(path, sep=';')
        return self.df

    def update_cell(self, row, column_name, value):
        self.df.at[row, column_name] = value
        self.save()

    def delete_row(self, row_index):
        self.df = self.df.drop(self.df.index[row_index]).reset_index(drop=True)
        self.save()

    def save(self):
        if self.csv_path:
            self.df.to_csv(self.csv_path, index=False, sep=';', 
                          quoting=csv.QUOTE_ALL, quotechar='"')