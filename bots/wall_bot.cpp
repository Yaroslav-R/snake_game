// bots/wall_bot.cpp — РАБОТАЕТ В СУДЬЕ
#include <bits/stdc++.h>
using namespace std;

const int SZ = 30;
int field[SZ][SZ];
pair<int,int> head;

void find_head() {
    for (int i = 0; i < SZ; i++)
        for (int j = 0; j < SZ; j++)
            if (field[i][j] == 1) {
                head = {i, j};
                return;
            }
}

char best_move() {
    int x = head.first, y = head.second;
    vector<pair<int,char>> cand;
    vector<pair<pair<int,int>,char>> dirs = {
        {{-1,0},'U'}, {{1,0},'D'}, {{0,-1},'L'}, {{0,1},'R'}
    };
    for (auto [d,c] : dirs) {
        int nx = x + d.first, ny = y + d.second;
        if (nx<0 || nx>=SZ || ny<0 || ny>=SZ) continue;
        if (field[nx][ny] != 0 && field[nx][ny] != 1000) continue;
        int dist = min({nx, SZ-1-nx, ny, SZ-1-ny});
        cand.emplace_back(-dist, c);
    }
    if (cand.empty()) return 'R';
    sort(cand.begin(), cand.end());
    return cand[0].second;
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);
    string line;
    while (true) {
        // читаем ровно SZ строк с числами (игнорируем пустые)
        for (int i = 0; i < SZ; ++i) {
            bool got = false;
            while (getline(cin, line)) {
                if (line.empty()) continue;
                istringstream iss(line);
                for (int j = 0; j < SZ; ++j) {
                    if (!(iss >> field[i][j])) {
                        field[i][j] = 0;
                    }
                }
                got = true;
                break;
            }
            if (!got) return 0; // EOF или чтение прервано
        }
        // Пропускаем одну пустую строку (разделитель)
        getline(cin, line);

        find_head();
        char mv = best_move();
        cout << mv << endl << endl;
        cout.flush();
    }
}