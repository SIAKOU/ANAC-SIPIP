import React from 'react';
import { Line } from 'react-chartjs-2';
import {
  Chart as ChartJS,
  CategoryScale,
  LinearScale,
  PointElement,
  LineElement,
  Title,
  Tooltip,
  Legend,
  Filler
} from 'chart.js';

// Enregistrer les modules Chart.js
ChartJS.register(
  CategoryScale,
  LinearScale,
  PointElement,
  LineElement,
  Title,
  Tooltip,
  Legend,
  Filler
);

// Détection automatique du thème sombre
const isDarkMode =
  window.matchMedia &&
  window.matchMedia("(prefers-color-scheme: dark)").matches;

const textColor = isDarkMode ? "#e3e3e3" : "#222";
const gridColor = isDarkMode ? "rgba(255,255,255,0.1)" : "rgba(0,0,0,0.05)";

const LineChart = ({ data, options, title }) => {
  // Validation des données
  const isValidData = data && 
                     typeof data === 'object' && 
                     Array.isArray(data.labels) && 
                     Array.isArray(data.datasets) && 
                     data.datasets.length > 0 &&
                     data.datasets.every(dataset => 
                       dataset && 
                       typeof dataset === 'object' && 
                       Array.isArray(dataset.data)
                     );

  // Ensure all data values are numbers
  let chartData = isValidData ? {...data} : {
    labels: [],
    datasets: []
  };

  if (isValidData) {
    chartData = {
      ...data,
      datasets: data.datasets.map(dataset => ({
        ...dataset,
        data: dataset.data.map(value => typeof value === 'number' ? value : 0)
      }))
    };
  }

  const defaultOptions = {
    responsive: true,
    maintainAspectRatio: false,

    plugins: {
      legend: {
        position: 'top',
        labels: {
          color: textColor,
          font: {
            family: 'Inter, Roboto, sans-serif',
            size: 13
          }
        }
      },
      title: {
        display: !!title,
        text: title,
        color: textColor,
        font: {
          size: 20,
          weight: 'bold',
          family: 'Inter, Roboto, sans-serif'
        },
        padding: { top: 10, bottom: 20 }
      },
      tooltip: {
        backgroundColor: "rgba(0,0,0,0.75)",
        titleColor: "#fff",
        bodyColor: "#eee",
        cornerRadius: 8,
        padding: 10
      }
    },

    interaction: {
      intersect: false,
      mode: 'index'
    },

    scales: {
      x: {
        ticks: { color: textColor },
        grid: { color: gridColor }
      },
      y: {
        beginAtZero: true,
        ticks: { color: textColor },
        grid: { color: gridColor }
      }
    },

    elements: {
      line: {
        tension: 0.4,
        borderWidth: 3
      },
      point: {
        radius: 4,
        hoverRadius: 6,
        hoverBorderWidth: 2
      }
    },

    animation: {
      duration: 1200,
      easing: 'easeInOutCubic'
    }
  };

  return (
    <div style={{ width: "100%", height: "380px" }}>
      <Line data={chartData} options={{ ...defaultOptions, ...options }} />
    </div>
  );
};

export default LineChart;
